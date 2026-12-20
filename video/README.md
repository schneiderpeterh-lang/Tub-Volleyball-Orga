# Erklärvideos TuB Helfer-Orga

Zwei Videos, gebaut aus einer **Demo-App mit erfundenen Testdaten** – nie mit der echten Datenbank.

| Video | Für | Ansicht | Szenen |
|---|---|---|---|
| `v1` | Eltern & Spieler (≤ 3 min) | Handy | `scenes/video1.json` |
| `v2` | Trainer & Orga, mit Admin-Kapitel (≤ 5 min) | PC | `scenes/video2.json` |

## Inhalt

- `scenes/*.json` – Drehbuch: Sprechtext, Einblendungen und Klick-Abfolge je Szene
- `drehbuch.md`, `sprechtexte.md` – daraus erzeugt (`python3 video/tools/build.py docs`)
- `demo/` – Testdaten für die PHP-App (`seed.php`, `config-demo.php` mit erfundenen Zugangsdaten, `sams-demo.csv`)
- `tools/record.cjs` – nimmt die Szenen mit Playwright auf
- `tools/render.cjs` – rendert Titelkarten und Hintergründe
- `tools/build.py` – Stimme, Aufnahme, Schnitt, Untertitel, Musik → `video/out/`

## Voraussetzungen

Die Videos zeigen die **PHP-App** (Version 5.x, All-Inkl). Ihr Code liegt nicht in diesem Repo:
- PHP-App entpackt in `/var/tmp/tubphp/app` (getestet mit App-Version 5.9) (oder `DEMO_APP_DIR` setzen), ohne echte `config.php`
- MariaDB mit leerer Datenbank `tubdemo` auf `127.0.0.1:3307`, Benutzer `tub` / `demo`, Schema aus `sql/schema.mysql.sql`
- PHP 8.2+ mit `pdo_mysql`, Node mit Playwright, ffmpeg (mit libass), espeak-ng mit `mbrola-de6` (Computerstimme), Python mit `qrcode[pil]`

`build.py` füllt die Demo-Datenbank bei jeder Aufnahme neu (`seed.php --reset`, bricht bei jeder anderen Datenbank ab)
und startet die App mit `php -S 127.0.0.1:8080`.

## Bauen

```bash
python3 video/tools/build.py v1               # Daten zurücksetzen, App starten, aufnehmen, schneiden
python3 video/tools/build.py v2
python3 video/tools/build.py v1 --no-record   # nur neu schneiden, z. B. nach neuen Sprachaufnahmen
```

Ergebnis: `video/out/v1-vorschau.mp4` (Computerstimme) bzw. `v1-final.mp4`, sobald alle Szenen eingesprochen sind.

## Eigene Stimme

Je Szene eine Datei nach `video/audio/<szene>.<endung>` legen, z. B. `video/audio/v1-02.m4a`
(Texte in `sprechtexte.md`). Stille wird abgeschnitten, die Lautstärke angeglichen, Szenenlänge passt sich an.

## Optional

- `video/assets/logo.png` – Vereinslogo für Titel- und Abschlusskarte (sonst 🏐)
- `video/config.json` – `{"app_url": "https://…"}` zeigt Link und QR-Code am Ende
