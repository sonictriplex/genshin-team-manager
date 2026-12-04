<?php
// Speichert den Build einer Figur ohne Team (Seite "Meine Figuren").
// POST {name, level, constellation, weapon, ..., artifact_stats, talents} -> legt den Build an oder aktualisiert ihn.
header('Content-Type: application/json; charset=utf-8');

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/auth_check.php';
require_once __DIR__ . '/helpers.php';

$user_id = require_login();

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    echo json_encode(["error" => "Methode nicht erlaubt."], JSON_UNESCAPED_UNICODE);
    exit();
}

$data = json_decode(file_get_contents('php://input'), true);
$charName = is_array($data) ? trim((string)($data['name'] ?? '')) : '';
if ($charName === '') {
    http_response_code(400);
    echo json_encode(["error" => "Charaktername fehlt."], JSON_UNESCAPED_UNICODE);
    exit();
}

try {
    // Nur Figuren aus den Stammdaten
    $stmt = $pdo->prepare("SELECT name FROM characters WHERE name = ?");
    $stmt->execute([$charName]);
    $found = $stmt->fetchColumn();
    if ($found === false) {
        http_response_code(404);
        echo json_encode(["error" => "Unbekannter Charakter."], JSON_UNESCAPED_UNICODE);
        exit();
    }

    save_user_character($pdo, $user_id, (string)$found, $data);
    echo json_encode(["message" => "Build von {$found} gespeichert."], JSON_UNESCAPED_UNICODE);
} catch (Exception $e) {
    error_log("builds.php: " . $e->getMessage());
    http_response_code(500);
    echo json_encode(["error" => "Fehler beim Speichern des Builds."], JSON_UNESCAPED_UNICODE);
}
