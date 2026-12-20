# Erklärvideos TuB Helfer-Orga

Zwei Videos, gebaut aus einer **Demo-App mit erfundenen Testdaten** – nie mit der echten Datenbank.

| Video | Für | Ansicht | Szenen |
|---|---|---|---|
| `v1` | Eltern & Spieler (≤ 3 min) | Handy | `scenes/video1.json` |
| `v2` | Trainer & Orga, mit Admin-Kapitel (≤ 5 min) | PC | `scenes/video2.json` |

## Inhalt

- `scenes/*.json` – Drehbuch: Sprechtext, Einblendungen und Klick-Abfolge je Szene
- `drehbuch.md`, `sprechtexte.md` – daraus erzeugt (`python3 video/tools/build.py docs`)
- `demo/` – Testdaten (`seed.py`, `reset.sh`, `sams-demo.csv`)
- `tools/record.cjs` – nimmt die Szenen mit Playwright auf
- `tools/render.cjs` – rendert Titelkarten und Hintergründe
- `tools/build.py` – Stimme, Aufnahme, Schnitt, Untertitel, Musik → `video/out/`

## Voraussetzungen

Python-Pakete aus `requirements.txt` plus `qrcode[pil]`, Node mit Playwright, ffmpeg (mit libass),
espeak-ng mit `mbrola-de6` (Computerstimme), eine lokale PostgreSQL-Datenbank `tubdemo`
(Standard: `postgresql://postgres@localhost:5433/tubdemo`, änderbar über `DEMO_DB_URL`; die App verlangt SSL).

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
