import os
from dataclasses import dataclass
from typing import Optional

from PySide6.QtWidgets import (
    QApplication, QCompleter, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QComboBox, QPushButton, QSpinBox, QLineEdit, QMessageBox, QDialog, QSpacerItem, QSizePolicy, QStyle, QStyleOption
)
from PySide6.QtCore import Qt, Signal, QMimeData, QPoint, QRectF, QSize
from PySide6.QtGui import QPixmap, QDrag, QPainter, QColor, QFontMetrics, QFont, QPainterPath, QIcon

from models import Character, ArtifactSet, DEFAULT_TALENTS, rename_legacy_stats, piece_icon_path
from manager import GenshinManager, DatabaseError
from dialogs import WeaponSearchDialog
from styles import element_badge_style, set_selected, tint_style, genshin_family, ELEMENT_COLORS, ACCENT


# --- Hilfsfunktionen ---

def combo_value(combo: QComboBox) -> str:
    """Liefert den Wert einer ComboBox: die Item-Daten falls gesetzt (Platzhalter -> ""), sonst den Text."""
    data = combo.currentData()
    return data if data is not None else combo.currentText()


def select_value(combo: QComboBox, value: str):
    """Wählt den Eintrag mit passendem Wert (Daten oder Text); sonst den ersten Eintrag."""
    idx = combo.findData(value)
    if idx < 0:
        idx = combo.findText(value)
    combo.setCurrentIndex(max(idx, 0))


def show_db_error(parent: QWidget, error: Exception):
    """Zeigt einen Datenbankfehler als Dialog an."""
    QMessageBox.critical(parent, "Datenbankfehler", str(error))


def section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("sectionTitle")
    return label


def muted(text: str) -> QLabel:
    return QLabel(f"<span style='color:#7a788e; font-size:10px;'>{text}</span>")


def normalize_build(build: dict, element: Optional[str] = None) -> dict:
    """Bringt ein Build in eine vergleichbare Form.

    `element` ist das Element des Charakters (bestimmt den Standard-Hauptwert des Kelchs).

    Artefakt-Slots mit Standardwerten zählen als nicht vorhanden, damit z.B. "nie ausgefüllt"
    und "Detailansicht geöffnet, nichts eingetragen" als gleich erkannt werden.
    """
    defaults = ArtifactPanel.default_stats(element)
    # Ältere Builds kennen das Feld "piece" (Teilname) noch nicht: fehlt es, gilt es als leer
    stats = {
        slot: values for slot, values in (build.get("artifact_stats") or {}).items()
        if not isinstance(values, dict) or {"piece": "", **values} != defaults.get(slot)
    }
    return {**build, "artifact_stats": stats}


# --- Kleine Widgets ---

class ClickableLineEdit(QLineEdit):
    """Schreibgeschütztes QLineEdit, das bei einem Klick ein Signal auslöst."""
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ChoiceButtonRow(QHBoxLayout):
    """Reihe von Auswahl-Buttons (z.B. C0–C6 oder Veredelung 1–5), genau einer ist ausgewählt."""

    def __init__(self, label: str, values: range, fmt=str, width: int = 24, selected: int = 0):
        super().__init__()
        self.setSpacing(3)
        title = QLabel(f"<b>{label}</b>")
        title.setObjectName("choiceLabel")
        self.addWidget(title)

        self.value = selected
        self.buttons: dict[int, QPushButton] = {}
        for val in values:
            btn = QPushButton(fmt(val))
            btn.setObjectName("choiceButton")
            btn.setFixedSize(width, 20)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, v=val: self.select(v))
            self.buttons[val] = btn
            self.addWidget(btn)
        self.addStretch()
        self.select(selected)

    def select(self, value: int):
        self.value = value
        for val, btn in self.buttons.items():
            set_selected(btn, val == value)


class FrostedMixin:
    """Milchglas-Effekt wie `backdrop-blur` in der Web-Version: Hinter dem (halbtransparenten) Widget erscheint der
    verwaschene Teil des Hintergrundbilds. Das Hintergrund-Widget (`frost_pixmap()`) liegt weiter oben im Fensterbaum."""

    FROST_RADIUS = 10

    def paintEvent(self, event):
        painter = QPainter(self)
        background = self.parentWidget()
        while background is not None and not hasattr(background, "frost_pixmap"):
            background = background.parentWidget()
        if background is not None:
            frost = background.frost_pixmap()
            if not frost.isNull():
                origin = self.mapTo(background, QPoint(0, 0))
                path = QPainterPath()
                path.addRoundedRect(QRectF(self.rect()), self.FROST_RADIUS, self.FROST_RADIUS)
                painter.setClipPath(path)
                painter.drawPixmap(0, 0, frost, origin.x(), origin.y(), self.width(), self.height())
                painter.setClipping(False)
        # Hintergrund und Rahmen aus dem Stylesheet (inkl. :hover) darüber zeichnen
        option = QStyleOption()
        option.initFrom(self)
        self.style().drawPrimitive(QStyle.PE_Widget, option, painter, self)


class AddCharacterSlotWidget(FrostedMixin, QFrame):
    FROST_RADIUS = 12

    """Platzhalter-Karte zum Hinzufügen eines neuen Charakters."""
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        plus_icon = QLabel("+")
        plus_icon.setObjectName("addSlotPlus")
        plus_icon.setAlignment(Qt.AlignCenter)

        text_label = QLabel("Charakter hinzufügen")
        text_label.setObjectName("addSlotText")
        text_label.setAlignment(Qt.AlignCenter)

        layout.addWidget(plus_icon)
        layout.addWidget(text_label)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()


TEAM_SIZE = 4
TEAM_MIME = "application/x-genshin-team-summary"   # Nutzdaten: der Teamname


class TeamSummaryCard(FrostedMixin, QFrame):
    """Karte in der Übersicht aller Teams: Teamname und die Icons der Charaktere. Ein Klick öffnet das Team."""
    clicked = Signal(str)
    move_requested = Signal(str, int)      # Teamname, Richtung (-1 = nach vorn, +1 = nach hinten)
    team_dropped = Signal(str, str)        # gezogenes Team, Team, auf dem es abgelegt wurde

    def __init__(self, name: str, members: list[Character], parent=None, can_move_back=False, can_move_forward=False, levels: Optional[dict] = None):
        super().__init__(parent)
        self.team_name = name
        self._press_pos: Optional[QPoint] = None
        self.setObjectName("teamCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Team öffnen")
        self.setAcceptDrops(True)

        layout = QVBoxLayout(self)
        head = QHBoxLayout()
        title = QLabel(name)
        title.setObjectName("teamCardTitle")
        head.addWidget(title, stretch=1)
        for text, direction, enabled, tip in (("‹", -1, can_move_back, "Nach vorn"), ("›", 1, can_move_forward, "Nach hinten")):
            button = QPushButton(text)
            button.setObjectName("teamMoveButton")
            button.setFixedSize(24, 24)
            button.setToolTip(tip)
            button.setEnabled(enabled)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _=False, d=direction: self.move_requested.emit(self.team_name, d))
            head.addWidget(button)
        layout.addLayout(head)

        # Vier gleich breite Plätze füllen die Kartenbreite; die Icons sind quadratisch und wachsen mit der Karte
        self._icons: list[tuple[QLabel, Optional[QPixmap]]] = []
        self._names: list[tuple[QLabel, str]] = []
        row = QGridLayout()
        row.setSpacing(10)
        for i in range(TEAM_SIZE):
            row.setColumnStretch(i, 1)
        for i, char in enumerate(members[:TEAM_SIZE]):
            icon = QLabel()
            icon.setAlignment(Qt.AlignCenter)
            border = "#d89f53" if char.rarity == 5 else "#a561c9"
            # Transparenter Hintergrund in der Farbe des Elements
            color = QColor(ELEMENT_COLORS.get(char.element, "#5bc0be"))
            background = f"rgba({color.red()}, {color.green()}, {color.blue()}, 90)"
            icon.setStyleSheet(f"border: 2px solid {border}; border-radius: 8px; background-color: {background};")
            # Charakterlevel klein oben links im Bild
            level_label = QLabel(str((levels or {}).get(char.name, 90)), icon)
            level_label.setStyleSheet("color: #ffffff; font-size: 10px; font-weight: bold; background: transparent; border: none;")
            level_label.adjustSize()
            level_label.move(6, 3)
            pixmap = QPixmap(char.icon_path) if char.icon_path and os.path.exists(char.icon_path) else None
            self._icons.append((icon, pixmap))
            row.addWidget(icon, 0, i, Qt.AlignHCenter)
            label = QLabel(char.name)
            label.setObjectName("teamCardMember")
            label.setAlignment(Qt.AlignCenter)
            label.setMinimumWidth(10)
            label.setToolTip(char.name)
            self._names.append((label, char.name))
            row.addWidget(label, 1, i)
        if not members:
            row.addWidget(muted("Keine Charaktere"), 0, 0, 1, TEAM_SIZE)
        layout.addLayout(row)
        layout.addStretch(1)      # Inhalt oben, falls die Karte höher ist (gleiche Zeilenhöhe wie die Nachbarkarte)
        # Die Breite bestimmt allein die Übersicht (gleich breite Spalten); die Icons richten sich danach
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._fit_icons()

    def _fit_icons(self):
        """Icongröße an die Kartenbreite anpassen (vier Plätze, quadratisch)."""
        layout = self.layout()
        margins = layout.contentsMargins()
        spacing = 10
        side = max(48, (self.width() - margins.left() - margins.right() - spacing * (TEAM_SIZE - 1)) // TEAM_SIZE)
        for icon, pixmap in self._icons:
            icon.setFixedSize(side, side)
            if pixmap is not None:
                icon.setPixmap(pixmap.scaled(side - 4, side - 4, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        for label, name in self._names:
            label.setText(label.fontMetrics().elidedText(name, Qt.ElideRight, side))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_icons()

    # --- Öffnen per Klick, Verschieben per Ziehen ---

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if (self._press_pos is not None and event.buttons() & Qt.LeftButton
                and (event.position().toPoint() - self._press_pos).manhattanLength() >= QApplication.startDragDistance()):
            self._press_pos = None
            self.start_drag()

    def mouseReleaseEvent(self, event):
        # Ein Klick (ohne Ziehen) öffnet das Team
        if event.button() == Qt.LeftButton and self._press_pos is not None:
            self._press_pos = None
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit(self.team_name)

    def start_drag(self):
        mime = QMimeData()
        mime.setData(TEAM_MIME, self.team_name.encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        preview = self.grab()
        drag.setPixmap(preview)
        drag.setHotSpot(QPoint(preview.width() // 2, 20))
        drag.exec(Qt.MoveAction)

    @staticmethod
    def _dragged_name(event) -> Optional[str]:
        mime = event.mimeData()
        if not mime.hasFormat(TEAM_MIME):
            return None
        return bytes(mime.data(TEAM_MIME).data()).decode("utf-8")

    def dragEnterEvent(self, event):
        name = self._dragged_name(event)
        if name is None:
            event.ignore()
            return
        event.acceptProposedAction()
        if name != self.team_name:
            set_selected(self, True)

    def dragLeaveEvent(self, event):
        set_selected(self, False)

    def dropEvent(self, event):
        set_selected(self, False)
        name = self._dragged_name(event)
        if name is None:
            event.ignore()
            return
        event.acceptProposedAction()
        if name != self.team_name:
            self.team_dropped.emit(name, self.team_name)


# --- Charakterkarte ---

# MIME-Typ beim Ziehen einer Karte; die Nutzdaten sind der Charaktername (innerhalb eines Teams eindeutig)
CARD_MIME = "application/x-genshin-team-card"
CARD_HEADER_HEIGHT = 140


class CardDropArea(QWidget):
    """Übersicht der Teamkarten: nimmt eine gezogene Karte an und meldet ihre neue Position.

    Die Zielposition ergibt sich aus der Zahl der anderen Karten, deren Mitte links vom Loslassen liegt.
    Beim Ziehen zeigt eine Linie, wo die Karte eingefügt wird.
    """
    card_dropped = Signal(str, int)   # Charaktername, neuer Index

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._indicator_x: Optional[int] = None

    def _other_cards(self, name: str) -> list:
        """Die Karten im Layout (ohne die gezogene). Nur das Layout zählt: entfernte Karten, die noch auf
        deleteLater() warten, sind zwar noch Kindobjekte, aber nicht mehr Teil des Teams."""
        layout = self.layout()
        widgets = (layout.itemAt(i).widget() for i in range(layout.count())) if layout else ()
        return [w for w in widgets if isinstance(w, CharacterCardWidget) and w.character.name != name]

    def target_index(self, name: str, x: int) -> int:
        return sum(1 for c in self._other_cards(name) if c.geometry().center().x() < x)

    def _indicator_for(self, name: str, x: int) -> Optional[int]:
        cards = sorted(self._other_cards(name), key=lambda c: c.geometry().x())
        if not cards:
            return None
        index = self.target_index(name, x)
        if index < len(cards):
            return cards[index].geometry().left() - 6
        return cards[-1].geometry().right() + 6

    @staticmethod
    def _name_of(event) -> Optional[str]:
        mime = event.mimeData()
        if not mime.hasFormat(CARD_MIME):
            return None
        return bytes(mime.data(CARD_MIME).data()).decode("utf-8")

    def dragEnterEvent(self, event):
        if self._name_of(event) is not None:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        name = self._name_of(event)
        if name is None:
            event.ignore()
            return
        event.acceptProposedAction()
        self._indicator_x = self._indicator_for(name, event.position().toPoint().x())
        self.update()

    def dragLeaveEvent(self, event):
        self._indicator_x = None
        self.update()

    def dropEvent(self, event):
        name = self._name_of(event)
        self._indicator_x = None
        self.update()
        if name is None:
            event.ignore()
            return
        event.acceptProposedAction()
        self.card_dropped.emit(name, self.target_index(name, event.position().toPoint().x()))

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._indicator_x is not None:
            painter = QPainter(self)
            painter.fillRect(self._indicator_x - 2, 10, 4, self.height() - 20, QColor(ACCENT))


class CharacterCardWidget(QFrame):
    """Charakterkarte mit Level, Sternbildern, Waffe, Artefakten und Talenten."""
    close_requested = Signal(object)
    toggle_detail_requested = Signal(object, bool)
    move_requested = Signal(object, int)   # Karte, Richtung (-1 = nach links, +1 = nach rechts)

    def __init__(self, character: Character, manager: GenshinManager, saved_data: dict = None, parent=None):
        super().__init__(parent)
        self._drag_start: Optional[QPoint] = None
        self.character = character
        self.manager = manager
        self.saved_data = saved_data or {}
        self.is_detail_open = False
        # Gesetzt, solange das Artefakt-Detailpanel dieser Karte angezeigt wird
        self.artifact_panel: Optional["ArtifactPanel"] = None
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet(tint_style("CharacterCardWidget", self.character.element))
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 10)
        main_layout.setSpacing(6)

        main_layout.addWidget(self._build_header())

        # Die Blöcke (Info/Sternbild, Waffe, Artefakte, Talente) sind Gruppen. Zusätzlicher Platz wird
        # gleichmäßig auf die Lücken zwischen den Gruppen verteilt, sodass unter dem letzten Block
        # derselbe Abstand bleibt wie links und rechts (10 px).
        info_layout = QVBoxLayout()
        info_layout.setContentsMargins(10, 4, 10, 0)
        info_layout.setSpacing(0)
        builders = (self._build_info, self._build_weapon, self._build_artifacts, self._build_talents)
        for i, build in enumerate(builders):
            if i:
                info_layout.addItem(QSpacerItem(0, 10, QSizePolicy.Minimum, QSizePolicy.Expanding))
            group = QVBoxLayout()
            group.setSpacing(10)
            build(group)
            info_layout.addLayout(group)
        main_layout.addLayout(info_layout, stretch=1)

    def _build_header(self) -> QFrame:
        header_frame = QFrame()
        header_frame.setObjectName("cardHeader")
        header_frame.setProperty("rarity", str(self.character.rarity))
        header_frame.setFixedHeight(CARD_HEADER_HEIGHT)
        header_frame.setCursor(Qt.OpenHandCursor)
        header_frame.setToolTip("Ziehen, um die Karte zu verschieben")

        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(8, 8, 8, 8)
        header_layout.setSpacing(0)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)

        rarity_badge = QLabel(f" <b>{self.character.rarity}★</b> ")
        rarity_badge.setObjectName("rarityBadge")

        close_btn = QPushButton("✕")
        close_btn.setObjectName("closeButton")
        close_btn.setFixedSize(22, 22)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(lambda: self.close_requested.emit(self))

        self.move_left_btn = self._move_button("‹", "Nach links", -1)
        self.move_right_btn = self._move_button("›", "Nach rechts", 1)

        top_bar.addWidget(rarity_badge)
        top_bar.addStretch()
        top_bar.addWidget(self.move_left_btn)
        top_bar.addWidget(self.move_right_btn)
        top_bar.addWidget(close_btn)
        header_layout.addLayout(top_bar)

        img_label = QLabel()
        img_label.setAlignment(Qt.AlignCenter)
        icon_path = self.character.icon_path
        if os.path.exists(icon_path):
            img_label.setPixmap(QPixmap(icon_path).scaledToHeight(85, Qt.SmoothTransformation))
        else:
            img_label.setObjectName("cardImagePlaceholder")
            img_label.setText(f"[ {self.character.name} ]")
        header_layout.addWidget(img_label)
        return header_frame

    def _move_button(self, text: str, tooltip: str, direction: int) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("moveButton")
        button.setFixedSize(22, 22)
        button.setToolTip(tooltip)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(lambda: self.move_requested.emit(self, direction))
        return button

    def set_move_enabled(self, left: bool, right: bool):
        """Schaltet die Pfeile an den Rändern des Teams ab."""
        self.move_left_btn.setEnabled(left)
        self.move_right_btn.setEnabled(right)

    # --- Karte per Drag & Drop verschieben (am Kopfbereich anfassen) ---

    def mousePressEvent(self, event):
        in_header = event.position().y() < CARD_HEADER_HEIGHT
        if event.button() == Qt.LeftButton and in_header and not self.is_detail_open:
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self._drag_start is not None and event.buttons() & Qt.LeftButton
                and (event.position().toPoint() - self._drag_start).manhattanLength() >= QApplication.startDragDistance()):
            self.start_drag()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start = None
        super().mouseReleaseEvent(event)

    def start_drag(self):
        self._drag_start = None
        mime = QMimeData()
        mime.setData(CARD_MIME, self.character.name.encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        preview = self.grab().scaledToWidth(max(1, self.width() // 2), Qt.SmoothTransformation)
        drag.setPixmap(preview)
        drag.setHotSpot(QPoint(preview.width() // 2, 20))
        drag.exec(Qt.MoveAction)

    def _build_info(self, layout: QVBoxLayout):
        name_elem_box = QHBoxLayout()
        name_label = QLabel(self.character.name)
        name_label.setObjectName("cardName")
        name_label.setMinimumWidth(0)
        name_label.setToolTip(self.character.name)
        self.name_label = name_label
        self.elem_badge = None
        elem_badge = QLabel(f" {self.character.element} ")
        elem_badge.setStyleSheet(element_badge_style(self.character.element))
        self.elem_badge = elem_badge
        name_elem_box.addWidget(name_label)
        name_elem_box.addStretch()
        name_elem_box.addWidget(elem_badge)
        layout.addLayout(name_elem_box)

        self.char_level_spin = self._level_spin(self.saved_data.get("level", 90))
        sub_info_box = QHBoxLayout()
        sub_info = QLabel(f"{self.character.region} · {self.character.weapon_type}")
        sub_info.setObjectName("cardSubInfo")
        sub_info_box.addWidget(sub_info)
        sub_info_box.addStretch()
        sub_info_box.addWidget(self.char_level_spin)
        layout.addLayout(sub_info_box)

        self.constellation_row = ChoiceButtonRow(
            "C", range(0, 7), fmt=lambda c: f"C{c}", width=26,
            selected=self.saved_data.get("constellation", 0)
        )
        layout.addLayout(self.constellation_row)

    def _fit_name(self):
        """Genshin-Schrift für den Namen; zu lange Namen werden verkleinert, bis sie ganz lesbar sind."""
        label = getattr(self, "name_label", None)
        if label is None or self.elem_badge is None:
            return
        family = genshin_family()
        available = self.width() - self.elem_badge.sizeHint().width() - 30
        size = 15
        while size > 8:
            font = QFont(family) if family else QFont()
            font.setBold(True)
            font.setPixelSize(size)
            if QFontMetrics(font).horizontalAdvance(self.character.name) <= available or available <= 0:
                break
            size -= 1
        quoted = f'font-family: "{family}"; ' if family else ""
        label.setStyleSheet(f"{quoted}font-size: {size}px; font-weight: bold;")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_name()

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_name()

    def _build_weapon(self, layout: QVBoxLayout):
        wpn_header_layout = QHBoxLayout()
        wpn_header_layout.setContentsMargins(0, 0, 0, 0)
        wpn_header_layout.setSpacing(4)
        wpn_header_layout.addWidget(section_title("Waffe"))

        btn_search_weapon = QPushButton("🔍")
        btn_search_weapon.setObjectName("iconButton")
        btn_search_weapon.setFixedSize(18, 18)
        btn_search_weapon.setCursor(Qt.PointingHandCursor)
        btn_search_weapon.setToolTip("Waffe suchen und filtern")
        btn_search_weapon.clicked.connect(self.open_weapon_search_dialog)
        wpn_header_layout.addWidget(btn_search_weapon)
        wpn_header_layout.addStretch()
        layout.addLayout(wpn_header_layout)

        self.wpn_input = ClickableLineEdit()
        self.wpn_input.setObjectName("weaponInput")
        self.wpn_input.setPlaceholderText("Waffe auswählen...")
        saved_wpn = self.saved_data.get("weapon", "")
        if saved_wpn:
            self.set_weapon(saved_wpn.replace("★", "").strip())
        else:
            matching = self.manager.get_weapons_by_type(self.character.weapon_type)
            if matching:
                self.set_weapon(matching[0].name)
        self.wpn_input.clicked.connect(self.open_weapon_search_dialog)

        self.wpn_level_spin = self._level_spin(self.saved_data.get("weapon_level", 90))

        wpn_box = QHBoxLayout()
        wpn_box.setSpacing(4)
        wpn_box.addWidget(self.wpn_input)
        wpn_box.addWidget(self.wpn_level_spin)
        layout.addLayout(wpn_box)

        self.refine_row = ChoiceButtonRow("V", range(1, 6), selected=self.saved_data.get("refinement", 1))
        layout.addLayout(self.refine_row)
        for btn in self.refine_row.buttons.values():
            btn.clicked.connect(self.update_weapon_tooltip)   # nach ChoiceButtonRow.select, der Wert ist schon gesetzt

    def _build_artifacts(self, layout: QVBoxLayout):
        art_header_layout = QHBoxLayout()
        art_header_layout.addWidget(section_title("Artefaktset"))
        self.toggle_stats_btn = QPushButton("+")
        self.toggle_stats_btn.setObjectName("toggleButton")
        self.toggle_stats_btn.setFixedSize(18, 18)
        self.toggle_stats_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_stats_btn.clicked.connect(self.toggle_detail_view)
        art_header_layout.addWidget(self.toggle_stats_btn)
        art_header_layout.addStretch()
        layout.addLayout(art_header_layout)

        self.art_combo = QComboBox()
        self.art_combo_2 = QComboBox()
        for combo in (self.art_combo, self.art_combo_2):
            combo.view().setMinimumWidth(300)

        # Platzhalter tragen den Wert "" und werden so nie als Set-Name gespeichert
        self.art_combo_2.addItem("— Zweites 2er-Set (optional) —", "")
        if self.manager.available_artifacts:
            for art in self.manager.available_artifacts:
                for combo in (self.art_combo, self.art_combo_2):
                    combo.addItem(art.name, art.name)
                    combo.setItemData(combo.count() - 1, art.bonus_tooltip(), Qt.ToolTipRole)   # Tooltip in der Auswahlliste
        else:
            self.art_combo.addItem("Keine Artefakte geladen", "")

        if "artifact" in self.saved_data:
            select_value(self.art_combo, self.saved_data["artifact"])
        if "artifact_2" in self.saved_data:
            select_value(self.art_combo_2, self.saved_data["artifact_2"])

        for combo in (self.art_combo, self.art_combo_2):
            combo.currentIndexChanged.connect(lambda _, c=combo: self.update_artifact_tooltip(c))
            self.update_artifact_tooltip(combo)
            layout.addWidget(combo)

    def _build_talents(self, layout: QVBoxLayout):
        layout.addWidget(section_title("Talente (A / E / Q)"))
        talents = self.saved_data.get("talents", {})

        talent_layout = QHBoxLayout()
        talent_layout.setSpacing(4)
        self.talent_spins = {}
        for key, label in (("attack", "A:"), ("skill", "E:"), ("burst", "Q:")):
            spin = QSpinBox()
            spin.setRange(1, 13)
            spin.setValue(talents.get(key, DEFAULT_TALENTS[key]))
            spin.setFixedWidth(48)
            self.talent_spins[key] = spin
            talent_layout.addWidget(muted(label))
            talent_layout.addWidget(spin)
        layout.addLayout(talent_layout)

    @staticmethod
    def _level_spin(value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(1, 90)
        spin.setValue(value)
        spin.setPrefix("Lvl ")
        spin.setFixedWidth(72)
        return spin

    # --- Aktionen ---

    def set_weapon(self, name: str):
        self.wpn_input.setText(name)
        self.wpn_input.setCursorPosition(0)
        self.update_weapon_tooltip()

    def update_weapon_tooltip(self):
        """Tooltip der Waffe: Beschreibung des Passivs bei der aktuellen Veredelung (sonst nur der Name)."""
        name = self.wpn_input.text()
        weapon = self.manager.get_weapon_by_name(name)
        refine_row = getattr(self, "refine_row", None)
        refinement = refine_row.value if refine_row else self.saved_data.get("refinement", 1)
        self.wpn_input.setToolTip((weapon.passive_tooltip(refinement) if weapon else "") or name)

    def open_weapon_search_dialog(self):
        dialog = WeaponSearchDialog(self.manager.available_weapons, self.character.weapon_type, parent=self)
        if dialog.exec() == QDialog.Accepted and dialog.selected:
            self.set_weapon(dialog.selected.name)

    def update_artifact_tooltip(self, combo: QComboBox):
        art = self.manager.get_artifact_by_name(combo_value(combo))
        combo.setToolTip(self.format_artifact_tooltip(art) if art else "")

    @staticmethod
    def format_artifact_tooltip(art: ArtifactSet) -> str:
        return art.bonus_tooltip()

    def toggle_detail_view(self):
        self.is_detail_open = not self.is_detail_open
        self.toggle_stats_btn.setText("-" if self.is_detail_open else "+")
        self.toggle_detail_requested.emit(self, self.is_detail_open)

    def get_card_data(self) -> dict:
        # Ist das Detailpanel offen, werden dessen aktuelle Werte übernommen
        if self.artifact_panel is not None:
            try:
                self.saved_data["artifact_stats"] = self.artifact_panel.get_stats()
            except RuntimeError:
                # Panel-Widgets wurden bereits gelöscht -> gespeicherte Werte nicht überschreiben
                self.artifact_panel = None

        return {
            "name": self.character.name,
            "level": self.char_level_spin.value(),
            "constellation": self.constellation_row.value,
            "weapon": self.wpn_input.text(),
            "weapon_level": self.wpn_level_spin.value(),
            "refinement": self.refine_row.value,
            "artifact": combo_value(self.art_combo),
            "artifact_2": combo_value(self.art_combo_2),
            "artifact_stats": self.saved_data.get("artifact_stats", {}),
            "talents": {key: spin.value() for key, spin in self.talent_spins.items()},
        }


# --- Artefakt-Detailpanel ---

@dataclass
class ArtifactSlotWidgets:
    piece: QComboBox
    rarity: QComboBox
    level: QSpinBox
    main: QComboBox
    main_val: QLineEdit
    subs: list[tuple[QComboBox, QLineEdit]]


class ArtifactPanel(QFrame):
    """Panel mit Einzelwerten (Level, Haupt- und Substats) der fünf Artefakte einer Karte."""

    SLOTS = [
        ("Blume", ["LP (Fix)"]),
        ("Feder", ["ANG (Fix)"]),
        ("Sanduhr", ["ANG%", "LP%", "VTD%", "Elementarkunde", "Aufladerate"]),
        ("Kelch", [
            "Pyro-SCH-Bonus%", "Hydro-SCH-Bonus%", "Kryo-SCH-Bonus%", "Elektro-SCH-Bonus%",
            "Anemo-SCH-Bonus%", "Geo-SCH-Bonus%", "Dendro-SCH-Bonus%", "Physischer SCH-Bonus%",
            "ANG%", "LP%", "VTD%", "Elementarkunde",
        ]),
        ("Krone", ["KT%", "KSCH%", "ANG%", "LP%", "VTD%", "Heilungsbonus%", "Elementarkunde"]),
    ]
    SUBSTATS = ["KT%", "KSCH%", "ANG%", "ANG (Fix)", "LP%", "LP (Fix)",
                "VTD%", "VTD (Fix)", "Elementarkunde", "Aufladerate"]
    RARITIES = ["5★", "4★"]
    MAX_LEVEL = {"5★": 20, "4★": 16}

    # Hauptwerte: (Start bei Lvl 0, Ende bei Maximal-Level) je Seltenheit nach den Genshin-Standardwerten
    _ELEMENT_DMG = {"5★": (7.0, 46.6), "4★": (6.3, 34.8)}
    MAIN_STAT_RANGES = {
        "LP (Fix)": {"5★": (717, 4780), "4★": (645, 3571)},
        "ANG (Fix)": {"5★": (47, 311), "4★": (42, 232)},
        "LP%": _ELEMENT_DMG,
        "ANG%": _ELEMENT_DMG,
        "VTD%": {"5★": (8.7, 58.3), "4★": (7.9, 43.5)},
        "Aufladerate": {"5★": (7.8, 51.8), "4★": (7.0, 38.7)},
        "Elementarkunde": {"5★": (28, 187), "4★": (25, 139)},
        "KT%": {"5★": (4.7, 31.1), "4★": (4.2, 23.2)},
        "KSCH%": {"5★": (9.3, 62.2), "4★": (8.4, 46.4)},
        "Heilungsbonus%": {"5★": (5.4, 35.9), "4★": (4.8, 26.8)},
        "Physischer SCH-Bonus%": {"5★": (8.7, 58.3), "4★": (7.9, 43.5)},
    }

    @classmethod
    def main_value_text(cls, stat: str, rarity: str, level: int) -> str:
        """Hauptwert linear zwischen Lvl 0 und Maximal-Level (Komma; 0 Nachkommastellen bei Fix-Werten und
        Elementarkunde, sonst 1). Leer, wenn der Wert nicht bekannt ist."""
        max_level = cls.MAX_LEVEL.get(rarity)
        ranges = cls.MAIN_STAT_RANGES.get(stat) or (cls._ELEMENT_DMG if stat.endswith("SCH-Bonus%") else None)
        if not max_level or not ranges or rarity not in ranges:
            return ""
        start, end = ranges[rarity]
        value = start + (end - start) * min(max(level, 0), max_level) / max_level
        whole = stat.endswith("(Fix)") or stat == "Elementarkunde"
        return f"{value:.{0 if whole else 1}f}".replace(".", ",")

    # Standard-Hauptwert des Kelchs je Element des Charakters
    GOBLET_BY_ELEMENT = {
        "Pyro": "Pyro-SCH-Bonus%", "Hydro": "Hydro-SCH-Bonus%", "Cryo": "Kryo-SCH-Bonus%",
        "Electro": "Elektro-SCH-Bonus%", "Anemo": "Anemo-SCH-Bonus%", "Geo": "Geo-SCH-Bonus%",
        "Dendro": "Dendro-SCH-Bonus%",
    }

    @classmethod
    def default_main_stat(cls, slot_name: str, main_stats: list[str], element: Optional[str]) -> str:
        """Standard-Hauptwert eines Slots: beim Kelch der Elementschaden des Charakters, sonst der erste Eintrag."""
        if slot_name == "Kelch":
            return cls.GOBLET_BY_ELEMENT.get(element, main_stats[0])
        return main_stats[0]

    @classmethod
    def default_stats(cls, element: Optional[str] = None) -> dict:
        """Die Werte, die ein unbearbeitetes Panel liefert (siehe set_stats({}) / get_stats())."""
        return {
            slot_name: {
                "piece": "", "rarity": cls.RARITIES[0], "level": 0,
                "main_stat": cls.default_main_stat(slot_name, main_stats, element), "main_value": "",
                "substats": [{"stat": "", "val": ""} for _ in range(4)],
            }
            for slot_name, main_stats in cls.SLOTS
        }

    def __init__(self, card: CharacterCardWidget, manager: GenshinManager, parent=None):
        super().__init__(parent)
        self.setObjectName("artifactPanel")
        element = card.character.element
        self.setStyleSheet(
            tint_style("QFrame#artifactPanel", element)
            + tint_style("QFrame#artifactSlot", element, darken=0.15, alpha=0.85, radius=8)
        )
        self.card = card
        self.manager = manager
        self.slots: dict[str, ArtifactSlotWidgets] = {}
        self._loading = False  # beim Laden gespeicherter Werte wird nichts neu berechnet

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        title = QLabel("<b>Artefakt-Einzelwerte, Level & Substats</b>")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        grid = QGridLayout()
        grid.setSpacing(8)
        for idx, (slot_name, main_stats) in enumerate(self.SLOTS):
            grid.addWidget(self._build_slot(slot_name, main_stats), idx // 2, idx % 2)
        for row in range(3):
            grid.setRowStretch(row, 1)

        # Die Buttons stehen in der freien Zelle neben der Krone, unten bündig mit den Slot-Karten.
        # So füllen die Karten die ganze Höhe, und unten bleibt derselbe Abstand wie seitlich.
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for text, tooltip, handler, primary in (
            ("Zurücksetzen", "Leert alle eingegebenen Artefakt-Einzelwerte dieser Karte", self.reset, False),
            ("Neu laden", "Lädt die gespeicherten Artefaktwerte aus der SQLite-Datenbank neu", self.reload, False),
            ("Speichern", "Speichert das Build dieses Charakters zentral in der SQLite-Datenbank", self.save, True),
        ):
            btn = QPushButton(text)
            btn.setToolTip(tooltip)
            if primary:
                btn.setObjectName("primaryButton")
            btn.clicked.connect(handler)
            buttons.addWidget(btn)
        grid.addLayout(buttons, 2, 1, Qt.AlignBottom | Qt.AlignRight)
        layout.addLayout(grid, stretch=1)

        self.set_stats(card.saved_data.get("artifact_stats", {}))
        # Wechselt ein Set, rücken dessen Teile in den Dropdowns nach oben (die Auswahl bleibt erhalten)
        for combo in (card.art_combo, card.art_combo_2):
            combo.currentIndexChanged.connect(self._on_sets_changed)

    def _build_slot(self, slot_name: str, main_stats: list[str]) -> QFrame:
        box = QFrame()
        box.setObjectName("artifactSlot")
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(6, 6, 6, 6)
        box_layout.setSpacing(0)

        title = QLabel(slot_name)
        title.setObjectName("slotTitle")
        level = QSpinBox()
        level.setRange(0, self.MAX_LEVEL[self.RARITIES[0]])
        level.setPrefix("+")
        level.setFixedWidth(50)
        rarity = QComboBox()
        rarity.addItems(self.RARITIES)
        rarity.setFixedWidth(50)

        head = QHBoxLayout()
        head.addWidget(title)
        head.addStretch()
        head.addWidget(muted("Lvl:"))
        head.addWidget(level)
        head.addWidget(rarity)
        box_layout.addLayout(head)

        piece = QComboBox()
        piece.setEditable(True)
        piece.setIconSize(QSize(28, 28))
        piece.setInsertPolicy(QComboBox.NoInsert)
        piece.lineEdit().setPlaceholderText("Teil wählen oder tippen …")
        piece.setToolTip("Name des Artefaktteils. Die Teile der gewählten Sets stehen oben (fett), "
                         "alle anderen darunter, so lässt sich auch ein Off-Piece auswählen.")
        completer = piece.completer()
        completer.setFilterMode(Qt.MatchContains)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        piece.view().setMinimumWidth(260)
        box_layout.addWidget(piece)

        # Zusätzliche Höhe wird gleichmäßig auf die Abschnitte des Slots verteilt
        box_layout.addItem(QSpacerItem(0, 4, QSizePolicy.Minimum, QSizePolicy.Expanding))

        main = QComboBox()
        main.addItems(main_stats)
        main_val = self._value_input()
        main_box = QHBoxLayout()
        main_box.addWidget(main)
        main_box.addWidget(main_val)
        box_layout.addLayout(main_box)

        box_layout.addItem(QSpacerItem(0, 4, QSizePolicy.Minimum, QSizePolicy.Expanding))

        subs = []
        sub_grid = QGridLayout()
        sub_grid.setSpacing(3)
        for i in range(4):
            cb = QComboBox()
            cb.addItem("— Keiner —", "")
            for opt in self.SUBSTATS:
                cb.addItem(opt, opt)
            val = self._value_input()
            sub_box = QHBoxLayout()
            sub_box.setSpacing(2)
            sub_box.addWidget(cb)
            sub_box.addWidget(val)
            sub_grid.addLayout(sub_box, i // 2, i % 2)
            subs.append((cb, val))
        box_layout.addLayout(sub_grid)

        self.slots[slot_name] = ArtifactSlotWidgets(piece, rarity, level, main, main_val, subs)
        # Level, Seltenheit oder Hauptwert geändert: Hauptwert neu berechnen (das Feld bleibt von Hand änderbar)
        level.valueChanged.connect(lambda _v, n=slot_name: self._recalc_main_value(n))
        rarity.currentIndexChanged.connect(lambda _i, n=slot_name: self._recalc_main_value(n))
        main.currentIndexChanged.connect(lambda _i, n=slot_name: self._recalc_main_value(n))
        return box

    def _recalc_main_value(self, slot_name: str):
        w = self.slots[slot_name]
        max_level = self.MAX_LEVEL.get(w.rarity.currentText(), 20)
        if w.level.maximum() != max_level:
            w.level.setMaximum(max_level)  # klemmt das Level bei Bedarf und löst valueChanged erneut aus
        if self._loading:
            return
        text = self.main_value_text(w.main.currentText(), w.rarity.currentText(), w.level.value())
        if text:
            w.main_val.setText(text)

    @staticmethod
    def _value_input() -> QLineEdit:
        edit = QLineEdit()
        edit.setPlaceholderText("Wert")
        edit.setFixedWidth(50)
        return edit

    # --- Teilnamen ---

    def _on_sets_changed(self, _index: int = 0):
        self.refresh_pieces()

    def _build_set_names(self) -> list[str]:
        return [combo_value(self.card.art_combo), combo_value(self.card.art_combo_2)]

    def refresh_pieces(self, selected: Optional[dict] = None):
        """Füllt die Teil-Dropdowns neu (Teile der Build-Sets zuerst). `selected`: Slotname -> Teilname, sonst bleibt die Auswahl."""
        set_names = self._build_set_names()
        bold = QFont()
        bold.setBold(True)
        for slot_name, w in self.slots.items():
            current = (selected or {}).get(slot_name) if selected is not None else self.piece_value(w)
            combo = w.piece
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("")
            options = self.manager.piece_options(slot_name, set_names)
            for name, in_set in options:
                icon_file = piece_icon_path(name)
                if icon_file:
                    combo.addItem(QIcon(icon_file), name)
                else:
                    combo.addItem(name)
                if in_set:
                    combo.setItemData(combo.count() - 1, bold, Qt.FontRole)
            if any(in_set for _, in_set in options) and not all(in_set for _, in_set in options):
                combo.insertSeparator(1 + sum(1 for _, in_set in options if in_set))
            if current and combo.findText(current, Qt.MatchFixedString) < 0:
                combo.addItem(current)  # Teil, das nicht (mehr) in den Stammdaten steht, bleibt erhalten
            idx = combo.findText(current or "", Qt.MatchFixedString)
            combo.setCurrentIndex(max(idx, 0))
            combo.blockSignals(False)

    @staticmethod
    def piece_value(w: ArtifactSlotWidgets) -> str:
        """Gewählter Teilname; Text, der zu keinem Eintrag passt, zählt als leer."""
        text = w.piece.currentText().strip()
        idx = w.piece.findText(text, Qt.MatchFixedString)
        return w.piece.itemText(idx) if idx >= 0 else ""

    # --- Werte lesen / setzen ---

    def set_stats(self, stats: dict):
        """Überträgt gespeicherte Werte in die Felder; fehlende Werte werden auf Standard gesetzt."""
        stats = rename_legacy_stats(stats)
        self._loading = True
        try:
            self._apply_stats(stats)
        finally:
            self._loading = False

    def _apply_stats(self, stats: dict):
        pieces = {}
        for slot_name in self.slots:
            saved = stats.get(slot_name)
            pieces[slot_name] = saved.get("piece", "") if isinstance(saved, dict) else ""
        self.refresh_pieces({k: v if isinstance(v, str) else "" for k, v in pieces.items()})
        for slot_name, w in self.slots.items():
            saved = stats.get(slot_name)
            if not isinstance(saved, dict):
                saved = {}
            select_value(w.rarity, saved.get("rarity", "5★"))
            w.level.setValue(saved.get("level", 0))
            main_stats = dict(self.SLOTS)[slot_name]
            select_value(w.main, saved.get("main_stat") or
                         self.default_main_stat(slot_name, main_stats, self.card.character.element))
            w.main_val.setText(str(saved.get("main_value", "")))

            subs = saved.get("substats", [])
            for i, (cb, val) in enumerate(w.subs):
                sub = subs[i] if i < len(subs) and isinstance(subs[i], dict) else {}
                select_value(cb, sub.get("stat", ""))
                val.setText(str(sub.get("val", "")))

    def get_stats(self) -> dict:
        return {
            slot_name: {
                "piece": self.piece_value(w),
                "rarity": w.rarity.currentText(),
                "level": w.level.value(),
                "main_stat": w.main.currentText(),
                "main_value": w.main_val.text(),
                "substats": [{"stat": combo_value(cb), "val": val.text()} for cb, val in w.subs],
            }
            for slot_name, w in self.slots.items()
        }

    # --- Button-Aktionen ---

    def reset(self):
        self.set_stats({})

    def reload(self):
        try:
            builds = self.manager.load_user_characters()
        except DatabaseError as e:
            show_db_error(self, e)
            return
        self.set_stats(builds.get(self.card.character.name, {}).get("artifact_stats", {}))

    def save(self):
        name = self.card.character.name
        try:
            self.manager.save_user_character(name, self.card.get_card_data())
        except DatabaseError as e:
            show_db_error(self, e)
            return
        QMessageBox.information(self, "Gespeichert",
                                f"Das Build für '{name}' wurde zentral in der SQLite-Datenbank gespeichert!")
