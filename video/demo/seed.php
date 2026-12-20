<?php
// Füllt die DEMO-Datenbank der PHP-App mit erfundenen Testdaten (nur für die Erklärvideos).
// Aufruf: TUB_CONFIG=/pfad/config-demo.php php video/demo/seed.php [--reset]
// Bricht ab, wenn die Datenbank nicht lokal ist oder nicht "tubdemo" heißt – echte Daten werden nie angefasst.
declare(strict_types=1);
date_default_timezone_set('Europe/Berlin');

$cfg = require getenv('TUB_CONFIG') ?: exit("TUB_CONFIG fehlt\n");
$dsn = $cfg['db_dsn'] ?? sprintf('mysql:host=%s;dbname=%s;charset=utf8mb4', $cfg['db_host'], $cfg['db_name']);
if (!preg_match('/^mysql:host=(127\.0\.0\.1|localhost);port=\d+;dbname=tubdemo;/', $dsn . ';')) {
    exit("Abbruch: Das ist nicht die lokale Demo-Datenbank ($dsn).\n");
}
$pdo = new PDO($dsn, $cfg['db_user'], $cfg['db_pass'], [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);

if (in_array('--reset', $argv, true)) {
    $pdo->exec('SET FOREIGN_KEY_CHECKS = 0');
    foreach (['task_assignments', 'event_attendance', 'tasks', 'events', 'parent_child', 'login_sessions', 'login_attempts', 'users'] as $t) {
        $pdo->exec("TRUNCATE TABLE $t");
    }
    $pdo->exec('SET FOREIGN_KEY_CHECKS = 1');
}
if ((int)$pdo->query('SELECT COUNT(*) FROM users')->fetchColumn() > 0) {
    exit("Abbruch: Die Demo-Datenbank ist nicht leer (mit --reset neu anlegen).\n");
}

const PASSWORT = 'Demo-Passwort-2027';
$jetzt = date('Y-m-d H:i:s');
$hash = password_hash(PASSWORT, PASSWORD_DEFAULT);
$q = function (string $sql, array $p = []) use ($pdo): int {
    $pdo->prepare($sql)->execute($p);
    return (int)$pdo->lastInsertId();
};

// Erster Samstag, der mindestens 20 Tage in der Zukunft liegt
$sa = new DateTimeImmutable('today +20 days');
while ($sa->format('N') !== '6') {
    $sa = $sa->modify('+1 day');
}
$tag = fn(int $plus, string $zeit) => $sa->modify("$plus days")->format('Y-m-d') . " $zeit:00";

// ---------- Personen ----------
$person = fn(string $name, string $mail, string $rolle, string $team) =>
    $q('INSERT INTO users (name, email, password_hash, rolle, team, dsgvo_akzeptiert, dsgvo_zeitpunkt, created_at) VALUES (?,?,?,?,?,1,?,?)',
       [$name, $mail, $hash, $rolle, $team, $jetzt, $jetzt]);
$kind = function (string $name, string $team, int $eltern) use ($q, $jetzt): int {
    $id = $q("INSERT INTO users (name, email, password_hash, rolle, team, parent_id, dsgvo_akzeptiert, dsgvo_zeitpunkt, created_at) VALUES (?,?,?,'Kind',?,?,1,?,?)",
             [$name, 'kind_' . bin2hex(random_bytes(6)) . '@tub.lokal', password_hash(bin2hex(random_bytes(16)), PASSWORD_DEFAULT), $team, $eltern, $jetzt, $jetzt]);
    $q('INSERT INTO parent_child (parent_id, child_id) VALUES (?, ?)', [$eltern, $id]);
    return $id;
};

$admin   = $person('Sabine Krüger', 'admin@demo.tub', 'Admin', '');
$orga    = $person('Petra Lange', 'orga@demo.tub', 'Organisator', '');
$trainer = $person('Jonas Weber', 'trainer@demo.tub', 'Trainer', 'U14');
$julia   = $person('Julia Becker', 'julia@demo.tub', 'Elternteil', 'U14');
$thomas  = $person('Thomas Schulte', 'thomas@demo.tub', 'Elternteil', 'U14');
$anna    = $person('Anna Hoffmann', 'anna@demo.tub', 'Elternteil', 'U14');
$markus  = $person('Markus Wolf', 'markus@demo.tub', 'Elternteil', 'U14, U16');
$sandra  = $person('Sandra Klein', 'sandra@demo.tub', 'Elternteil', 'U16');
$person('Lukas Brandt', 'lukas@demo.tub', 'Spieler', 'U18');
$kind('Mia Becker', 'U14', $julia);
$ben  = $kind('Ben Schulte', 'U14', $thomas);
$lena = $kind('Lena Hoffmann', 'U14', $anna);
$paul = $kind('Paul Wolf', 'U14', $markus);
$kind('Emma Klein', 'U16', $sandra);

// ---------- Spiele und Aufgaben ----------
$spiel = fn(string $titel, string $beginn, string $ort, string $teams, ?string $ausr = null) =>
    $q('INSERT INTO events (titel, beginn, ort, betroffene_teams, ausrichtung, created_at) VALUES (?,?,?,?,?,?)', [$titel, $beginn, $ort, $teams, $ausr, $jetzt]);
$aufgabe = fn(?int $ev, string $kat, string $text, int $max, int $pkt, string $teams, ?string $beginn = null) =>
    $q('INSERT INTO tasks (event_id, kategorie, beschreibung, max_helfer, punkte, beginn, betroffene_teams, erstellt_von, created_at) VALUES (?,?,?,?,?,?,?,?,?)',
       [$ev, $kat, $text, $max, $pkt, $beginn, $teams, $trainer, $jetzt]);
$eintrag = fn(int $task, int $wer, ?string $kommentar = null) =>
    $q('INSERT INTO task_assignments (task_id, user_id, kommentar, created_at) VALUES (?,?,?,?)', [$task, $wer, $kommentar, $jetzt]);
$zusage = fn(int $ev, int $wer, string $status) =>
    $q('INSERT INTO event_attendance (event_id, user_id, status, updated_at) VALUES (?,?,?,?)', [$ev, $wer, $status, $jetzt]);

// Vergangener Spieltag – damit es schon Helferpunkte gibt
$alt = $spiel('TuB Bocholt U14 vs. Bocholter TV', date('Y-m-d', strtotime('-1 day')) . ' 10:00:00', 'Sporthalle Mussum, Bocholt', 'U14', 'heim');
$t = $aufgabe($alt, 'Kuchen / Catering', 'Kuchen und Getränke für die Cafeteria', 3, 2, 'U14');
$eintrag($t, $markus, 'Apfelkuchen');
$eintrag($t, $thomas, 'Waffeln');
$t = $aufgabe($alt, 'Aufbau / Abbau', 'Netze und Bänke', 3, 1, 'U14');
$eintrag($t, $markus);
$eintrag($t, $anna);
$t = $aufgabe($alt, 'Schiedsgericht', 'Wir stellen das Schiedsgericht für dieses Spiel.', 2, 2, 'U14');
$eintrag($t, $paul);

// Heimspiel U14
$heim = $spiel('TuB Bocholt U14 vs. SV Rhede', $tag(0, '10:00'), 'Sporthalle Mussum, Bocholt', 'U14', 'heim');
$t = $aufgabe($heim, 'Kuchen / Catering', 'Kuchen und Getränke für die Cafeteria', 3, 2, 'U14');
$eintrag($t, $thomas, 'Marmorkuchen');
$t = $aufgabe($heim, 'Aufbau / Abbau', 'Netze und Bänke ab 9 Uhr', 4, 1, 'U14');
$eintrag($t, $anna);
$aufgabe($heim, 'Schiedsgericht', 'Wir stellen das Schiedsgericht für das zweite Spiel.', 2, 2, 'U14');
$zusage($heim, $ben, 'dabei');
$zusage($heim, $lena, 'dabei');
$zusage($heim, $paul, 'abgesagt');

// Auswärtsspiel U14 mit Fahrdienst
$aus = $spiel('SC Borken vs. TuB Bocholt U14', $tag(7, '11:00'), 'Mergelsberg-Halle (46325 Borken)', 'U14', 'auswaerts');
$aufgabe($aus, 'Fahrdienst', 'Abfahrt 9:45 Uhr am Parkplatz der Sporthalle Mussum', 3, 2, 'U14');
$zusage($aus, $ben, 'dabei');

// Schiedsgericht-Einsatz U14 und weitere Spiele
$sr = $spiel('VC Bottrop U14 vs. DJK Coesfeld U14', $tag(14, '13:00'), 'Dieter-Renz-Halle (46236 Bottrop)', 'U14');
$aufgabe($sr, 'Schiedsgericht', 'Wir stellen das Schiedsgericht für dieses Spiel.', 2, 2, 'U14');
$spiel('TuB Bocholt U14 vs. TV Isselburg', $tag(21, '14:00'), 'Sporthalle Mussum, Bocholt', 'U14', 'heim');
$spiel('TuB Bocholt U16 vs. ASV Süchteln', $tag(0, '15:00'), 'Sporthalle Mussum, Bocholt', 'U16', 'heim');
$spiel('Ahauser SV vs. TuB Bocholt U18', $tag(8, '12:00'), 'Sporthalle Ahaus (48683 Ahaus)', 'U18', 'auswaerts');

// Aufgaben ohne Spiel
$aufgabe(null, 'Kuchen / Catering', 'Kuchenspende für den Neujahrsempfang der Abteilung', 4, 2, 'U14, U16', $tag(-6, '17:00'));
$aufgabe(null, 'Aufbau / Abbau', 'Ballwagen und Geräteraum aufräumen', 3, 1, 'U14, U16', $tag(-4, '18:00'));
$aufgabe(null, 'Trikots waschen', 'Trikotsatz nach dem Heimspiel waschen', 1, 1, 'U14', $tag(1, '18:00'));

printf("Demodaten angelegt. Erster Spieltag: %s. Passwort aller Demo-Konten: %s\n", $sa->format('d.m.Y'), PASSWORT);
