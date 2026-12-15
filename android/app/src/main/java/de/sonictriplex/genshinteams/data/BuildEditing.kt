package de.sonictriplex.genshinteams.data

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.Json

/** Auswahllisten der Build-Bearbeitung (identisch zu web/index.html und desktop/widgets.py). */
object BuildOptions {
    const val NONE = "— Keiner —"
    val RARITIES = listOf("5★", "4★")
    val SUBSTATS = listOf(
        "KT%", "KSCH%", "ANG%", "ANG (Fix)", "LP%", "LP (Fix)", "VTD%", "VTD (Fix)", "Elementarkunde", "Aufladerate",
    )
    val MAIN_STATS: Map<String, List<String>> = mapOf(
        "Blume" to listOf("LP (Fix)"),
        "Feder" to listOf("ANG (Fix)"),
        "Sanduhr" to listOf("ANG%", "LP%", "VTD%", "Elementarkunde", "Aufladerate"),
        "Kelch" to listOf(
            "Pyro-SCH-Bonus%", "Hydro-SCH-Bonus%", "Kryo-SCH-Bonus%", "Elektro-SCH-Bonus%", "Anemo-SCH-Bonus%",
            "Geo-SCH-Bonus%", "Dendro-SCH-Bonus%", "Physischer SCH-Bonus%", "ANG%", "LP%", "VTD%", "Elementarkunde",
        ),
        "Krone" to listOf("KT%", "KSCH%", "ANG%", "LP%", "VTD%", "Heilungsbonus%", "Elementarkunde"),
    )

    /** Maximal-Level der Artefakte je Seltenheit. */
    val ARTIFACT_MAX_LEVEL = mapOf("5★" to 20, "4★" to 16)

    private val ELEMENT_DMG = mapOf("5★" to (7.0 to 46.6), "4★" to (6.3 to 34.8))

    /** Hauptwerte: (Wert bei Lvl 0 bis Wert bei Maximal-Level) je Seltenheit nach den Genshin-Standardwerten. */
    private val MAIN_STAT_RANGES: Map<String, Map<String, Pair<Double, Double>>> = mapOf(
        "LP (Fix)" to mapOf("5★" to (717.0 to 4780.0), "4★" to (645.0 to 3571.0)),
        "ANG (Fix)" to mapOf("5★" to (47.0 to 311.0), "4★" to (42.0 to 232.0)),
        "LP%" to ELEMENT_DMG,
        "ANG%" to ELEMENT_DMG,
        "VTD%" to mapOf("5★" to (8.7 to 58.3), "4★" to (7.9 to 43.5)),
        "Aufladerate" to mapOf("5★" to (7.8 to 51.8), "4★" to (7.0 to 38.7)),
        "Elementarkunde" to mapOf("5★" to (28.0 to 187.0), "4★" to (25.0 to 139.0)),
        "KT%" to mapOf("5★" to (4.7 to 31.1), "4★" to (4.2 to 23.2)),
        "KSCH%" to mapOf("5★" to (9.3 to 62.2), "4★" to (8.4 to 46.4)),
        "Heilungsbonus%" to mapOf("5★" to (5.4 to 35.9), "4★" to (4.8 to 26.8)),
        "Physischer SCH-Bonus%" to mapOf("5★" to (8.7 to 58.3), "4★" to (7.9 to 43.5)),
    )

    /**
     * Hauptwert linear zwischen Lvl 0 und Maximal-Level (Komma; 0 Nachkommastellen bei Fix-Werten und
     * Elementarkunde, sonst 1), oder null, wenn der Wert nicht bekannt ist.
     */
    fun mainValueText(stat: String, rarity: String, level: Int): String? {
        val maxLevel = ARTIFACT_MAX_LEVEL[rarity] ?: return null
        val ranges = MAIN_STAT_RANGES[stat] ?: ELEMENT_DMG.takeIf { stat.endsWith("SCH-Bonus%") } ?: return null
        val (start, end) = ranges[rarity] ?: return null
        val value = start + (end - start) * level.coerceIn(0, maxLevel) / maxLevel
        val whole = stat.endsWith("(Fix)") || stat == "Elementarkunde"
        return java.lang.String.format(java.util.Locale.GERMANY, if (whole) "%.0f" else "%.1f", value)
    }

    const val LEVEL_MAX = 90
    const val TALENT_MAX = 13
}

/** Platzhalter wie "— Zweites 2er-Set (optional) —" gelten als "nichts gewählt". */
fun isPlaceholder(value: String) = value.isBlank() || value.startsWith("—")

/**
 * Bringt einen Build in die Form für die Bearbeitung: alle fünf Artefakt-Slots vorhanden, je 4 Substats,
 * Hauptwert aus der erlaubten Liste (wie die Web-Version, die immer alle Slots speichert).
 */
fun Build.normalized(): Build = copy(
    artifact = if (isPlaceholder(artifact)) "" else artifact,
    artifact2 = if (isPlaceholder(artifact2)) "" else artifact2,
    artifactStats = ARTIFACT_SLOTS.associateWith { slotName ->
        val mains = BuildOptions.MAIN_STATS.getValue(slotName)
        val slot = artifactStats[slotName] ?: ArtifactSlot(rarity = "5★", level = 0)
        slot.copy(
            rarity = slot.rarity.ifBlank { "5★" },
            mainStat = currentStatName(slot.mainStat).takeIf { it in mains } ?: mains.first(),
            substats = (slot.substats + List(4) { Substat() }).take(4),
        )
    },
)

/** Beschreibung des Passivs bei der gegebenen Veredelung (1–5), oder null, wenn die Waffe keins hat. */
fun Weapon.passiveText(refinement: Int): String? {
    val texts = passive?.text?.takeIf { it.isNotEmpty() } ?: return null
    val step = refinement.coerceIn(1, texts.size)
    return "${passive.name} (Veredelung $step)\n\n${texts[step - 1]}"
}

/** Set-Boni (1er, 2er, 4er) als Text, oder null, wenn das Set keine Beschreibung hat. */
fun ArtifactSet.bonusText(): String? {
    val parts = listOf("1er" to bonus1pc, "2er" to bonus2pc, "4er" to bonus4pc)
        .filter { it.second.isNotBlank() }.map { "${it.first}-Bonus: ${it.second}" }
    return parts.takeIf { it.isNotEmpty() }?.joinToString("\n\n")
}

/** Ein Eintrag der Teil-Auswahl: [inBuildSet] = das Teil gehört zu einem der beiden Sets des Builds. */
data class PieceOption(val name: String, val setName: String, val inBuildSet: Boolean)

/**
 * Auswahl für das Teil eines Slots: zuerst die Teile der Sets des Builds, danach die aller übrigen Sets
 * alphabetisch. So lässt sich auch ein Off-Piece (ein Teil aus einem anderen Set) wählen.
 */
fun pieceOptions(artifacts: List<ArtifactSet>, slotName: String, buildSets: List<String>): List<PieceOption> {
    val wanted = buildSets.filter { it.isNotBlank() }.toSet()
    val all = artifacts.mapNotNull { set ->
        set.pieces[slotName]?.takeIf { it.isNotBlank() }?.let { PieceOption(it, set.name, set.name in wanted) }
    }.distinctBy { it.name }
    return all.filter { it.inBuildSet } + all.filterNot { it.inBuildSet }.sortedBy { it.name.lowercase() }
}

/**
 * Nach einer Änderung von Level, Seltenheit oder Hauptwert: Level auf das Maximum der Seltenheit begrenzen und
 * den Hauptwert neu berechnen (das Wertfeld bleibt danach von Hand änderbar).
 */
fun ArtifactSlot.recalculated(): ArtifactSlot {
    val maxLevel = BuildOptions.ARTIFACT_MAX_LEVEL[rarity] ?: return this
    val lvl = level.coerceIn(0, maxLevel)
    val text = BuildOptions.mainValueText(mainStat, rarity, lvl) ?: return copy(level = lvl)
    return copy(level = lvl, mainValue = text)
}

fun Build.withSlot(slotName: String, change: (ArtifactSlot) -> ArtifactSlot): Build {
    val slot = artifactStats[slotName] ?: return this
    return copy(artifactStats = artifactStats + (slotName to change(slot)))
}

fun ArtifactSlot.withSubstat(index: Int, change: (Substat) -> Substat): ArtifactSlot =
    copy(substats = substats.mapIndexed { i, s -> if (i == index) change(s) else s })

/** JSON mit allen Feldern (auch Standardwerten), wie der Server sie erwartet. */
private val SaveJson = Json {
    encodeDefaults = true
    explicitNulls = false
}

/** Body für `POST api/transfer.php` im Modus "merge": nur die übergebenen Builds und Teams werden geschrieben. */
fun importPayload(builds: List<Build> = emptyList(), teams: List<Team> = emptyList()): String = SaveJson.encodeToString(
    ImportRequest.serializer(),
    ImportRequest("merge", ExchangeFile(EXCHANGE_FORMAT, EXCHANGE_VERSION, builds = builds, teams = teams)),
)

/** Anfrage an teams.php, die die Reihenfolge der Teams speichert: {"order": ["Team A", "Team B", ...]}. */
fun teamOrderPayload(names: List<String>): String =
    buildJsonObject { put("order", JsonArray(names.map { JsonPrimitive(it) })) }.toString()

/** Verschiebt das Element an Position [from] nach [to] (z. B. um die Reihenfolge im Team zu ändern). */
fun <T> List<T>.moved(from: Int, to: Int): List<T> {
    if (from !in indices || to !in indices || from == to) return this
    return toMutableList().apply { add(to, removeAt(from)) }
}

const val MAX_TEAM_SIZE = 4
const val MAX_TEAM_NAME = 255

/**
 * Prüft einen Teamnamen und gibt eine Fehlermeldung zurück, oder null wenn er gültig ist.
 * [original] ist der bisherige Name beim Bearbeiten (darf unverändert bleiben).
 */
fun validateTeamName(name: String, existing: List<String>, original: String?): String? {
    val trimmed = name.trim()
    return when {
        trimmed.isEmpty() -> "Bitte einen Teamnamen eingeben."
        trimmed.length > MAX_TEAM_NAME -> "Der Teamname ist zu lang."
        trimmed != original && trimmed in existing -> "Ein Team mit diesem Namen gibt es schon."
        else -> null
    }
}

@kotlinx.serialization.Serializable
data class ImportRequest(val mode: String, val data: ExchangeFile)

@kotlinx.serialization.Serializable
data class ImportResponse(val builds: Int = 0, val teams: Int = 0, val skipped: List<String> = emptyList())
