<?php
// Konfiguration NUR für die lokale Demo-App der Erklärvideos: erfundene Zugangsdaten, Platzhalter-Vereinscode.
return [
    'db_dsn' => 'mysql:host=127.0.0.1;port=3307;dbname=tubdemo;charset=utf8mb4',
    'db_user' => 'tub',
    'db_pass' => 'demo',
    'vereinscode' => 'demo-code-2027',
    'cookie_secure' => false,
    'teams' => ['U12', 'U13', 'U14', 'U16', 'U18', 'U20', 'Herren 1', 'Herren 2', 'Herren 3', 'Herren 4', 'Damen 1'],
];
