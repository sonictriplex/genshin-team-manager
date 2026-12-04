# Änderungsverlauf

Die Android-App wird nicht als fertige APK verteilt, sondern bei Bedarf selbst gebaut (siehe [android/README.md](android/README.md)); die Web-Version läuft per `deploy/deploy.sh` auf dem Server, der Desktop direkt aus dem Repo. Dieser Verlauf fasst die wichtigsten Änderungen zusammen. Mit 1.6.0 und wieder ab 1.9.1 haben Web, Android und Desktop dieselbe Versionsnummer (dazwischen liefen sie getrennt; der „Über“-Dialog war bereits in den ersten 1.6.0-Ständen enthalten und ist hier unter 1.6.1 beschrieben); frühere Web-Versionen (1.0.0–1.4.0) sind rückwirkend aus dem Git-Verlauf vergeben.

## Web 1.10.0 (04.12.2026)
- Neue Seite „Meine Figuren“ im Benutzermenü (unter „Neues Team“): zeigt alle Figuren mit gespeichertem Build, auch solche, die in keinem Team stehen. Jede Karte zeigt Icon (Rahmen nach Seltenheit, Hintergrund nach Element), Level, Sternbild, Waffe mit Veredelung, Talente und die Teams der Figur. Suche, Elementfilter und Sortierung (Name, Level, Sternbild, Seltenheit) sind dabei. Die Daten kommen aus dem bestehenden `transfer.php`, am Server ändert sich nichts
- Ein Klick auf eine Figur öffnet ihre Detailseite: im geöffneten Team, sonst im ersten Team mit dieser Figur, sonst in einem neuen Team („Neues Team“), das mit „Speichern“ gesichert wird
- „+ Figur hinzufügen“ auf der Seite „Meine Figuren“: eine neue Figur lässt sich auch ohne Team anlegen (Standard-Build, danach öffnet sich ihre Detailseite). Die Detailseite hat dazu den Knopf „Build speichern“, der nur den Build sichert, ohne ein Team zu speichern. Neuer Endpunkt `builds.php` (POST); `teams.php` und `builds.php` teilen sich die Speicherfunktion `save_user_character()` in `helpers.php`. Auf dem Server kommt dadurch eine neue Datei dazu
- Figuren lassen sich auf der Seite „Meine Figuren“ löschen (Papierkorb-Knopf auf der Karte). Nach einer Rückfrage, die die betroffenen Teams nennt, werden der Build und die Figur in allen Teams des Nutzers entfernt; die Teams bleiben bestehen. API: `DELETE builds.php?name=`

## Android 1.10.0 (04.12.2026)
- Nur die Versionsnummer (versionCode 24)

## Desktop 1.10.0 (04.12.2026)
- Nur die Versionsnummer

## 1.9.1 (14.11.2026)
Ab dieser Version tragen Web, Android und Desktop wieder dieselbe Versionsnummer.
- Die Teil-Auswahl der Artefakt-Slots zeigt zu jedem Teil sein Icon (Blume, Feder, Sanduhr, Kelch, Krone). Die Bilder liegen unter `shared/assets/images/artifacts/` (96 × 96 px, Quelle: Enka-UI-Bilder) und heißen wie der Teilname nach der üblichen Namensregel (z. B. `blume_eines_abenteurers.png`). Fehlt ein Bild, bleibt der Platz leer
- Web: Das gewählte Teil zeigt sein Icon auch im Feld der Detailansicht, nicht nur in der geöffneten Liste
- Desktop: Das Teil-Dropdown der Artefakt-Slots zeigt die Icons
- Android: Die Teil-Suche der Artefakt-Slots und die Build-Ansicht (Handy und Tablet) zeigen die Icons

## Web 1.8.1 (14.11.2026)
- Die Bilder liegen nach Typ getrennt in Unterordnern von `shared/assets/images/` (`characters`, `weapons`, `ui`). Die Pfade in `stammdaten.json` (jetzt für alle Waffen angegeben), im Web-Frontend, im Admin-Menü, im Update-Werkzeug und im Deploy-Skript sind angepasst. Auf dem Server müssen die Bilder in den neuen Ordnern liegen (`deploy.sh` lädt sie hoch).

## Desktop 1.7.3 (14.11.2026)
- Bilder werden aus den neuen Unterordnern geladen; ältere Datenbanken mit den früheren Pfaden finden ihre Bilder weiter über den Namen. Waffen mit Bindestrich im Namen (z. B. „Homa-Stab“) bekommen nun auch ihr Icon

## Android 1.7.3 (14.11.2026)
- Bilder liegen in den neuen Unterordnern (siehe Web 1.8.1); Waffen mit Bindestrich im Namen zeigen nun ihr Icon

## Web 1.8.0 (14.11.2026)
- „Passwort ändern“ im Benutzermenü: aktuelles Passwort und zweimal das neue (6 bis 72 Zeichen); der Server prüft das aktuelle (falsch = „Das aktuelle Passwort ist falsch.“, zählt für die Begrenzung der Anmeldeversuche). Andere angemeldete Geräte (z. B. die Android-App) müssen sich danach neu anmelden, diese Sitzung bleibt. API: `auth.php?action=change_password`
- **Administratoren** (Konto in `web/api/admins.local.php`, nicht im Git) sehen im Benutzermenü „Stammdaten aktualisieren“: Der Dialog gleicht Charaktere und Waffen mit der Datenquelle ab und trägt die ausgewählten samt Bildern ein. Die Region der Charaktere kommt aus genshin-db (im Dialog vorausgewählt), Waffen bekommen ihr Passiv von dort; Einträge, die genshin-db nicht kennt (vermutlich noch nicht erschienen), werden nicht eingetragen. API: `stammdaten.php`, Status: `auth.php?action=status` liefert zusätzlich `is_admin`
- Der Region-Filter der Charakterauswahl baut sich aus den vorhandenen Charakteren auf (neue Regionen wie Nod-Krai erscheinen automatisch)
- Neue Charaktere (u. a. Varesa, Sigewinne, Escoffier, Skirk, Columbina, Mitya, Vesna, Odette) und 46 fehlende Waffenbilder; das Passiv des Megamagischen Schwerts des ultimativen Oberherrn fehlte und ist ergänzt
- Neu im Repository: `tools/update_stammdaten.py` (Stammdaten prüfen und ergänzen, mit `--auto` auch committen, deployen und die Datenbank aktualisieren) und `tools/remote_sql.py` (SQL ohne phpMyAdmin auf dem Server ausführen). Migrationen `007` bis `011` (neue Charaktere und Waffen)
- Android und Desktop bleiben auf 1.7.2; sie bekommen die neuen Charaktere mit dem nächsten Build bzw. beim ersten Start einer neuen Datenbank

## Web 1.7.2 (13.11.2026)
- Teil-Auswahl der Artefakt-Slots: eigenes Dropdown mit Suchfeld statt der einfachen Browser-Liste. Die Suche findet Teil- und Setnamen (z. B. „gladiator“), die Gruppen „Teile der gewählten Sets“ und „Weitere Teile (Off-Piece)“ bleiben, jeder Eintrag zeigt sein Set. Bedienung auch per Tastatur (Pfeile, Enter, Escape), Klick daneben schließt
- Die Stats „DEF%“ und „DEF (Fix)“ heißen jetzt „VTD%“ und „VTD (Fix)“ (Verteidigung), bei den Hauptwerten von Sanduhr und Krone und bei den Substats. Bereits gespeicherte Builds werden automatisch umgewandelt: `teams.php` und `transfer.php` wandeln beim Lesen und Speichern um, die neue Migration `006_stat_vtd.sql` stellt zusätzlich die gespeicherten Daten um (einmal ausführen)

## Android 1.7.2 (13.11.2026)
- Die Stats „DEF%“ und „DEF (Fix)“ heißen jetzt „VTD%“ und „VTD (Fix)“. Alte Builds (vom Server, aus dem Zwischenspeicher oder aus Dateien) werden beim Laden umgewandelt, der Hauptwert fällt beim Bearbeiten nicht auf den ersten Eintrag zurück

## Desktop 1.7.2 (13.11.2026)
- Die Stats „DEF%“ und „DEF (Fix)“ heißen jetzt „VTD%“ und „VTD (Fix)“. Gespeicherte Builds in der Datenbank werden beim Start umgewandelt, ebenso importierte ältere Export-Dateien

## Web 1.7.1 (13.11.2026)
- Tooltips mit den Beschreibungen: an den beiden Set-Auswahlen und ihren Einträgen die Set-Boni (1er/2er/4er), an der Waffe das Passiv passend zur gewählten Veredelung und in der Waffensuche das Passiv bei Veredelung 1
- Die Passiv-Texte der Waffen liegen in der Datenbank (Spalte `weapons.passive_json`, neue Migration `005_weapon_passives.sql`, ca. 390 KB); ohne die Migration fehlen nur die Waffen-Tooltips

## Android 1.7.1 (13.11.2026)
- Set-Boni und Waffen-Passiv lassen sich über „ⓘ Beschreibung anzeigen“ aufklappen (Build-Ansicht und Bearbeiten, das Passiv folgt der gewählten Veredelung); in den Auswahllisten für Waffen und Artefaktsets stehen die ersten Zeilen der Beschreibung unter dem Namen

## Desktop 1.7.1 (13.11.2026)
- Tooltips mit fester Breite: Set-Boni an den Set-Auswahlen und in deren Auswahlliste, Waffen-Passiv an der Waffe (folgt der Veredelung) und in der Waffensuche. Ältere Datenbanken bekommen die Passiv-Texte beim Start automatisch aus `shared/stammdaten.json`

## Web 1.7.0 (13.11.2026)
- Detailkarte: Je Artefakt-Slot (Blume, Feder, Sanduhr, Kelch, Krone) lässt sich jetzt der Name des Teils auswählen (z. B. „Zuflucht des Gladiators“). Die Teile der gewählten Sets stehen oben, darunter alle anderen, damit auch ein Off-Piece (bei 4er-Sets oder 2+2) möglich ist
- Die Teilnamen liegen in der Datenbank (Spalte `artifacts.pieces_json`, neue Migration `004_artifact_pieces.sql`) und werden im Build gespeichert und exportiert (Feld `piece` je Slot)

## Android 1.7.0 (13.11.2026)
- Build bearbeiten: Je Artefakt-Slot gibt es eine Auswahl für den Teilnamen mit Suche (Teile der gewählten Sets zuerst, dazu alle anderen für ein Off-Piece); die Build-Ansicht zeigt das Teil an

## Desktop 1.7.0 (13.11.2026)
- Artefakt-Detailpanel: Je Slot ein Suchfeld mit Vorschlägen für den Teilnamen (Teile der gewählten Sets fett oben, dazu alle anderen). Ältere Datenbanken bekommen die Teilnamen beim Start automatisch aus `shared/stammdaten.json`

## Web 1.6.4 (11.11.2026)
- „Über“-Dialog: Das media-matrix-Logo ist anklickbar und öffnet www.media-matrix.de in einem neuen Tab

## Android 1.6.4 (11.11.2026)
- „Über“-Dialog: Das media-matrix-Logo ist antippbar und öffnet www.media-matrix.de im Browser

## Desktop 1.6.4 (11.11.2026)
- „Über“-Dialog: Das media-matrix-Logo ist anklickbar (Zeigerhand) und öffnet www.media-matrix.de im Standardbrowser

## Web 1.6.3 (11.11.2026)
- Anmeldeseite: Die Überschrift „GENSHIN IMPACT Team & Build Manager“ steht zentriert über der Anmeldebox statt darin, und das Hintergrundbild ist wieder zu sehen (leicht abgedunkelt wie auf der Hauptseite, statt fast schwarz und verwischt)

## Android 1.6.3 (11.11.2026)
- Nur die Versionsnummer (gemeinsame Version 1.6.3); funktional ändert sich in der App nichts

## Desktop 1.6.3 (11.11.2026)
- Nur die Versionsnummer (gemeinsame Version 1.6.3); funktional ändert sich am Desktop nichts

## Web 1.6.2 (11.11.2026)
- Anmeldeseite: Überschrift „GENSHIN IMPACT Team & Build Manager“ in der Genshin-Schrift (wie in der Kopfzeile)

## Android 1.6.2 (11.11.2026)
- Anmeldeseite: gleicher Titel wie in der Web-Version („GENSHIN IMPACT Team & Build Manager“) statt „Genshin Teams“
- Das Feld „Server“ ist in allen Varianten wieder da (bisher nur in Debug und Staging), vorbelegt mit der zuletzt benutzten Adresse bzw. `https://genshin-manager.media-matrix.de/`; Release-Builds erlauben weiterhin nur HTTPS

## Desktop 1.6.2 (11.11.2026)
- Nur die Versionsnummer: Web, Android und Desktop tragen wieder gemeinsam dieselbe Version (1.6.2). Funktional ändert sich am Desktop nichts

## Desktop 1.6.1 (11.11.2026)
- Neuer „Über“-Dialog (Menü Hilfe → Über…): Paimon-Bild, Name, Version, Kurzbeschreibung, Hinweis „Inoffizielles Fanprojekt, nicht mit HoYoverse verbunden“ und das media-matrix-Logo
- Die Versionsnummer steht jetzt im Code (`APP_VERSION` in `desktop/models.py`); ein Test gleicht sie mit diesem Changelog ab

## Web 1.6.1 (11.11.2026)
- Neuer „Über“-Dialog (Benutzermenü → Über): Paimon-Bild, Name, Version, Kurzbeschreibung, Fanprojekt-Hinweis und das media-matrix-Logo; schließt per Schließen-Knopf, Escape oder Klick daneben
- Ein Test gleicht die angezeigte Version mit diesem Changelog ab

## Android 1.6.1 (11.11.2026)
- Neuer „Über“-Dialog (Menü ⋮ → Über): Paimon-Bild, Name, Version, Kurzbeschreibung, Fanprojekt-Hinweis und das media-matrix-Logo; die Version kommt automatisch aus der App

## Desktop 1.6.0 (11.11.2026)
- Web, Android und Desktop tragen jetzt gemeinsam die Version 1.6.0. Ein Konto zum Löschen gibt es am Desktop nicht (lokale Daten)

## Web 1.6.0 (11.11.2026)
- Konto löschen: Benutzermenü → „Konto löschen“, nach Passwortabfrage werden Konto, Teams und Builds endgültig gelöscht (auch in der Android-App). Neuer Endpunkt `auth.php?action=delete_account`, keine Migration nötig, Test `web/tests/api_delete_account.sh`

## Android 1.6.0 (11.11.2026)
- Konto löschen: Menü ⋮ → „Konto löschen“, nach Passwortabfrage werden Konto, Teams und Builds endgültig gelöscht (auch in der Web-Version)

## Android 1.5.0 (11.11.2026)
- Tablet-Layout: Teams in zwei (Hochformat) bzw. drei Spalten (Querformat), Build-Ansicht und -Bearbeitung zweispaltig; Inhalt ist zentriert und in der Breite begrenzt
- Handys bleiben im Hochformat gesperrt; Tablets lassen sich frei drehen, ohne dass ungespeicherte Änderungen beim Drehen verloren gehen

## Android 1.4.2 (10.11.2026)
- Knopf „Neues Team“ unten rechts zeigt nur noch ein „+“

## Desktop 1.1.4 (10.11.2026)
- Rahmen der Teamkarten (auch beim Darüberfahren mit der Maus) wird wieder angezeigt

## Desktop 1.1.3 (10.11.2026)
- Hintergrundbild leicht verwaschen, hinter den Teamkarten als Milchglas (wie in der Web-Version)

## Desktop 1.1.2 (10.11.2026)
- Fenster startet mit 1080×670 und lässt sich nicht kleiner ziehen

## Desktop 1.1.1 (10.11.2026)
- Verschieben-Pfeile auf den Teamkarten sind wieder sichtbar (neue runde Knöpfe)

## Desktop 1.1.0 (10.11.2026)
- Hintergrundbild wie in der Web- und Android-Version (mit dunkler Abdeckung)

## Web 1.4.0 (10.11.2026)
- Übersicht aller Teams: Charakterlevel klein oben links im Bild, Bilder mit transparentem Hintergrund in der Elementfarbe, durchsichtigere Teamkarten (auch Desktop und Android)
- Charakternamen auf den Charakterkarten in der Genshin-Schrift; zu lange Namen werden verkleinert, bis sie ganz lesbar sind (auch Desktop)

## Android 1.4.1 (10.11.2026)
- Teamliste: Charakterlevel klein oben links im Bild, Bilder mit transparentem Hintergrund in der Elementfarbe, durchsichtigere Teamkarten
- Zu lange Titel (z. B. Charakternamen) werden verkleinert, bis sie ganz lesbar sind

## Android 1.4.0 (09.11.2026)
- Teams in der Liste per Pfeil nach oben/unten verschieben; die Reihenfolge wird auf dem Server gespeichert

## Web 1.3.0 (09.11.2026)
- Teams in der Übersicht verschieben (Pfeile und Drag & Drop); die Reihenfolge wird gespeichert (neue Spalte `teams.position`, Migration `003_team_position.sql`, `teams.php` nimmt `{order: [...]}` an; auch Desktop und Android)
- Ein Charakter, der schon in einem anderen Team ist, behält beim Hinzufügen zu einem neuen Team seinen Build (vorher startete er mit Standardwerten und überschrieb den gespeicherten Build)

## Android 1.3.0 (08.11.2026)
- App-Icon zeigt Lan Yan
- Hintergrundbild wie in der Web-Version

## Web 1.2.0 (08.11.2026)
- Übersicht aller Teams (zwei pro Zeile, Icons füllen die Kartenbreite); die Seite startet damit, „Alle Teams“ und „Neues Team“ stehen im Menü (auch Desktop)
- Teams lassen sich umbenennen
- Logo the media-matrix zentriert im Footer

## Android 1.2.1 (07.11.2026)
- Überschrift der Teamliste: „Team & Build Manager“

## Web 1.1.0 (07.11.2026)
- Token-Login für Apps (`auth.php?action=token`, Migration `001_api_tokens.sql`); der Token wird auch als `X-Auth-Token` akzeptiert
- Begrenzung von Anmelde- und Registrierungsversuchen (HTTP 429, `Retry-After`), Migration `002_auth_attempts.sql`
- Kopfzeile wie in der Android-App: Benutzermenü, kompakte Team-Steuerung, Löschen als Symbolknopf (auch Desktop)
- Teamkarten per Drag & Drop und Pfeilen verschieben (auch Desktop)
- Fehlermeldungen der API verraten keine Interna mehr

## Android 1.2.0
- **Konto erstellen** direkt in der App (Registrierung mit Passwortwiederholung, Eingaben werden vorab geprüft)
- Leere Teamliste verweist auf „Neues Team“

## Android 1.1.1
- Aufgeräumte Kopfzeile: Titel einzeilig, „Neu laden“ als Symbol, „Abmelden“ im Menü, „Neues Team“ als Knopf unten rechts
- Teamkarten mit Symbolen für Bearbeiten und Löschen; nichts bricht mehr mitten im Wort um

## Android 1.1.0
- **Offline-Cache** für Teams und Builds (Anzeige ohne Verbindung, Bearbeiten dann gesperrt)
- **Feste Server-Adresse** (kein Serverfeld mehr im Release)

## Android 1.0.1
- Token zusätzlich im Header `X-Auth-Token` (der Hoster reicht `Authorization` nicht an PHP durch)

## Android 1.0.0
- Erste Version: Anmeldung per Token, Teams und Builds ansehen, bearbeiten und speichern, Charaktere umsortieren, Genshin-Design

## Web 1.0.0 (06.11.2026)
- Erste Version in diesem Repository: Anmeldung und Registrierung, Teams und Builds pro Charakter, Detailbereich für Artefakte, Import und Export als JSON (kompatibel mit dem Desktop)

## Projekt
- Desktop, Web und Android in einem Repository, gemeinsame Daten in `shared/` (Stammdaten, Bilder, Austauschformat mit Schema)
- Tests für alle drei Clients (Android 24, Web 24 plus API-Tests, Desktop 20)
- Deploy-Skript `deploy/deploy.sh` (FTPS, nur Geändertes, mit Sicherung)
