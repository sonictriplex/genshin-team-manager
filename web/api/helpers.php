<?php
// Gemeinsame Hilfsfunktionen für teams.php, builds.php und transfer.php

/** Begrenzt einen Zahlenwert auf einen Bereich (Fallback bei ungültiger Eingabe). */
function clamp_int($value, int $min, int $max, int $default): int {
    if (!is_numeric($value)) return $default;
    return max($min, min($max, (int)$value));
}

/** Platzhaltertexte wie "— Zweites 2er-Set (optional) —" werden zu einem leeren Wert. */
function clean_set($value): string {
    $v = trim((string)$value);
    if ($v === '' || mb_strpos($v, '—') === 0) return '';
    return $v;
}

/** Ältere Namen der Stats (DEF heißt jetzt VTD, Verteidigung) -> aktueller Name; alles andere bleibt unverändert. */
function current_stat_name($stat) {
    static $renamed = ['DEF%' => 'VTD%', 'DEF (Fix)' => 'VTD (Fix)'];
    return is_string($stat) ? ($renamed[$stat] ?? $stat) : $stat;
}

/** Wendet current_stat_name auf Haupt- und Substats aller Slots an (Daten, die vor der Umbenennung gespeichert wurden). */
function rename_legacy_stats($stats) {
    if (!is_array($stats)) return $stats;
    foreach ($stats as $slotName => $slot) {
        if (!is_array($slot)) continue;
        if (isset($slot['main_stat'])) $stats[$slotName]['main_stat'] = current_stat_name($slot['main_stat']);
        if (isset($slot['substats']) && is_array($slot['substats'])) {
            foreach ($slot['substats'] as $i => $sub) {
                if (is_array($sub) && isset($sub['stat'])) $stats[$slotName]['substats'][$i]['stat'] = current_stat_name($sub['stat']);
            }
        }
    }
    return $stats;
}

/**
 * Bringt artifact_stats in ein sauberes, immer gleiches Format:
 * - Rückgabe ist ein assoziatives Array (Slot => Daten) oder leer
 * - jeder Slot hat genau 4 Substats der Form {stat, val}
 * - piece (Name des Artefaktteils) ist, falls vorhanden, ein String mit höchstens 255 Zeichen
 */
function normalize_artifact_stats($stats): array {
    if (!is_array($stats)) return [];

    $clean = [];
    foreach ($stats as $slotName => $slot) {
        if (!is_string($slotName) || !is_array($slot)) continue;

        $subsIn = (isset($slot['substats']) && is_array($slot['substats']))
        ? array_values($slot['substats'])
        : [];

        $subs = [];
        for ($i = 0; $i < 4; $i++) {
            $e = $subsIn[$i] ?? [];

            // Altformat: "KT% + 3.9"
            if (is_string($e)) {
                $parts = explode('+', $e, 2);
                $e = ['stat' => trim($parts[0]), 'val' => trim($parts[1] ?? '')];
            }
            if (!is_array($e)) $e = [];

            $subs[] = [
                'stat' => (string)($e['stat'] ?? ''),
                'val'  => (string)($e['val'] ?? '')
            ];
        }

        $slot['substats'] = $subs;
        if (isset($slot['main_stat'])) $slot['main_stat'] = current_stat_name($slot['main_stat']);
        foreach ($slot['substats'] as $i => $sub) $slot['substats'][$i]['stat'] = current_stat_name($sub['stat']);
        if (array_key_exists('piece', $slot)) {
            $slot['piece'] = is_string($slot['piece']) ? mb_substr(trim($slot['piece']), 0, 255) : '';
        }
        $clean[$slotName] = $slot;
    }
    return $clean;
}

/**
 * Legt den Build einer Figur für diesen Nutzer an oder aktualisiert ihn (user_characters, UNIQUE user_id + char_name).
 * $m hat das Format eines Team-Mitglieds ({level, constellation, weapon, ..., artifact_stats, talents}); alles wird begrenzt/bereinigt.
 */
function save_user_character(PDO $pdo, int $user_id, string $charName, array $m): void {
    $cleanStats = normalize_artifact_stats($m['artifact_stats'] ?? []);
    $statsJson = json_encode(count($cleanStats) > 0 ? $cleanStats : new stdClass(), JSON_UNESCAPED_UNICODE);
    $talents = is_array($m['talents'] ?? null) ? $m['talents'] : [];

    $stmt = $pdo->prepare("
        INSERT INTO user_characters (
            user_id, char_name, level, constellation, weapon, weapon_level, refinement,
            artifact, artifact_2, talent_attack, talent_skill, talent_burst, artifact_stats_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            level=VALUES(level), constellation=VALUES(constellation), weapon=VALUES(weapon),
            weapon_level=VALUES(weapon_level), refinement=VALUES(refinement), artifact=VALUES(artifact),
            artifact_2=VALUES(artifact_2), talent_attack=VALUES(talent_attack), talent_skill=VALUES(talent_skill),
            talent_burst=VALUES(talent_burst), artifact_stats_json=VALUES(artifact_stats_json)
    ");
    $stmt->execute([
        $user_id,
        $charName,
        clamp_int($m['level'] ?? 90, 1, 90, 90),
        clamp_int($m['constellation'] ?? 0, 0, 6, 0),
        (string)($m['weapon'] ?? ''),
        clamp_int($m['weapon_level'] ?? 90, 1, 90, 90),
        clamp_int($m['refinement'] ?? 1, 1, 5, 1),
        clean_set($m['artifact'] ?? ''),
        clean_set($m['artifact_2'] ?? ''),
        clamp_int($talents['attack'] ?? 1, 1, 13, 1),
        clamp_int($talents['skill'] ?? 1, 1, 13, 1),
        clamp_int($talents['burst'] ?? 1, 1, 13, 1),
        $statsJson
    ]);
}
