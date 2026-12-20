#!/usr/bin/env python3
"""Baut die Erklärvideos der TuB Helfer-Orga.

    python3 video/tools/build.py v1            # Video 1 komplett (Aufnahme + Schnitt)
    python3 video/tools/build.py v2 --no-record # nur neu schneiden (z. B. nach neuen Sprachaufnahmen)
    python3 video/tools/build.py docs           # Drehbuch und Sprechtexte neu erzeugen

Ablauf: Stimme je Szene (eigene Aufnahme aus video/audio/ oder Computerstimme) → Demo-App mit
Testdaten starten und Szenen aufnehmen → Hintergründe/Karten rendern → Szenen schneiden →
Untertitel einbrennen, Ton und Musik mischen → video/out/<id>.mp4
"""
import argparse
import html
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIDEO = ROOT / "video"
TOOLS = VIDEO / "tools"
FPS = 30
W, H = 1920, 1080
LILA, DUNKEL, AUBERGINE, FLIEDER = "#82368c", "#5e2766", "#1f1030", "#c99ce1"
DEMO_DB = os.environ.get("DEMO_DB_URL", "postgresql://postgres@localhost:5433/tubdemo")
AUDIO_EXT = (".wav", ".m4a", ".mp3", ".aac", ".ogg", ".opus", ".flac", ".mp4", ".caf", ".amr")


def sh(cmd, **kw):
    r = subprocess.run(cmd, **kw)
    if r.returncode:
        sys.exit(f"Fehler bei: {' '.join(map(str, cmd))[:300]}")
    return r


def ffmpeg(*args):
    sh(["ffmpeg", "-v", "error", "-y", *map(str, args)])


def duration(path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


def load(vid):
    data = json.loads((VIDEO / "scenes" / f"video{vid[1:]}.json").read_text())
    cfg_file = VIDEO / "config.json"
    cfg = json.loads(cfg_file.read_text()) if cfg_file.exists() else {}
    return data, cfg


# ---------------------------------------------------------------- Stimme
def make_audio(data, build):
    adir = build / "audio"
    adir.mkdir(parents=True, exist_ok=True)
    durations, sources = {}, {}
    for s in data["szenen"]:
        out = adir / f"{s['id']}.wav"
        user = next((p for p in sorted((VIDEO / "audio").glob(s["id"] + ".*")) if p.suffix.lower() in AUDIO_EXT), None)
        if user:
            # eigene Aufnahme: Stille am Anfang/Ende entfernen, Lautstärke angleichen
            ffmpeg("-i", user, "-af",
                   "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,"
                   "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse,"
                   "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11",
                   "-ar", 48000, "-ac", 1, out)
            sources[s["id"]] = "eigene Aufnahme"
        else:
            raw = adir / f"{s['id']}-tts.wav"
            sh(["espeak-ng", "-v", "mb-de6", "-s", "150", "-w", str(raw), s["text"]])
            ffmpeg("-i", raw, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", 48000, "-ac", 1, out)
            raw.unlink()
            sources[s["id"]] = "Computerstimme"
        durations[s["id"]] = round(duration(out), 2)
    (build / "durations.json").write_text(json.dumps(durations, indent=2))
    return durations, sources


# ---------------------------------------------------------------- Demo-App
def port_open(port):
    with socket.socket() as so:
        return so.connect_ex(("127.0.0.1", port)) == 0


def start_demo_app(build):
    if "supabase" in DEMO_DB or "pooler" in DEMO_DB:
        sys.exit("DEMO_DB_URL zeigt auf die echte Datenbank – Abbruch.")
    if port_open(8501):
        sys.exit("Port 8501 ist belegt. Bitte laufende Streamlit-App beenden.")
    sh([str(VIDEO / "demo" / "reset.sh")], env={**os.environ, "DEMO_DB_URL": DEMO_DB})
    run = build / "app-run"
    (run / ".streamlit").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / ".streamlit" / "config.toml", run / ".streamlit" / "config.toml")
    (run / ".streamlit" / "secrets.toml").write_text(
        f'DB_URL = "{DEMO_DB}"\nVEREINSCODE = "demo-code-2027"\n')
    log = open(build / "streamlit.log", "w")
    proc = subprocess.Popen(
        ["streamlit", "run", str(ROOT / "app.py"), "--server.port", "8501", "--server.headless", "true",
         "--browser.gatherUsageStats", "false", "--client.toolbarMode", "viewer"],
        cwd=run, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(60):
        if port_open(8501):
            break
        time.sleep(0.5)
    time.sleep(3)
    return proc


def record(data, build, only):
    proc = start_demo_app(build)
    try:
        sh(["node", str(TOOLS / "record.cjs"), str(VIDEO / "scenes" / f"video{data['id'][1:]}.json"), str(build), *only],
           cwd=ROOT)
    finally:
        proc.terminate()
        proc.wait(timeout=20)


# ---------------------------------------------------------------- Grafiken
CSS = f"""
@font-face {{ font-family: Inter; src: local('Inter'); }}
* {{ box-sizing: border-box; margin: 0; }}
body {{ width: {W}px; height: {H}px; font-family: Inter, 'Source Sans 3', sans-serif; color: #fff; overflow: hidden; }}
.bg {{ position: absolute; inset: 0; background: radial-gradient(1200px 800px at 85% 40%, {DUNKEL} 0%, {AUBERGINE} 70%); }}
.ball {{ position: absolute; border-radius: 50%; border: 2px solid rgba(201,156,225,.12); }}
.eyebrow {{ font-size: 24px; letter-spacing: .18em; text-transform: uppercase; color: {FLIEDER}; font-weight: 700; }}
"""


def balls():
    return ('<div class="ball" style="width:900px;height:900px;left:-300px;top:520px"></div>'
            '<div class="ball" style="width:600px;height:600px;left:-150px;top:670px"></div>'
            '<div class="ball" style="width:500px;height:500px;right:-200px;top:-220px"></div>')


def logo_html(cfg, size):
    logo = VIDEO / (cfg.get("logo") or "assets/logo.png")
    if logo.exists():
        return f'<img src="file://{logo}" style="width:{size}px;height:{size}px;object-fit:contain">'
    return (f'<div style="width:{size}px;height:{size}px;border-radius:50%;background:{LILA};display:grid;'
            f'place-items:center;font-size:{int(size*0.55)}px;box-shadow:0 0 0 10px rgba(201,156,225,.25)">🏐</div>')


def card_html(data, cfg, s):
    art = s["karte"]
    if art == "intro":
        body = f"""
        <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:36px;text-align:center">
          {logo_html(cfg, 220)}
          <div class="eyebrow">TuB Bocholt 1907 e.V. · Volleyball</div>
          <div style="font-size:92px;font-weight:800;line-height:1.05">Helfer-<span style="color:{FLIEDER}">Orga</span></div>
          <div style="font-size:44px;font-weight:600">{html.escape(data['titel'].split('–')[-1].strip())}</div>
          <div style="font-size:32px;color:{FLIEDER}">{html.escape(data['untertitel'])}</div>
        </div>"""
    elif art == "outro":
        url = (cfg.get("app_url") or "").strip()
        if url:
            qr = build_qr(url)
            ziel = (f'<img src="file://{qr}" style="width:300px;height:300px;border-radius:24px;background:#fff;padding:18px">'
                    f'<div style="font-size:46px;font-weight:700">{html.escape(url.replace("https://", ""))}</div>')
        else:
            ziel = (f'<div style="font-size:40px;max-width:1300px;line-height:1.35">Den Link zur App und den Vereinscode<br>'
                    f'bekommst du von deinem Trainer oder der Orga.</div>')
        zeile = "Jetzt registrieren und mithelfen!" if data["geraet"] == "handy" else "Danke für euren Einsatz!"
        body = f"""
        <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:34px;text-align:center">
          {logo_html(cfg, 150)}
          <div style="font-size:76px;font-weight:800">{zeile}</div>
          {ziel}
          <div class="eyebrow" style="margin-top:20px">TuB Helfer-Orga · Spieltage, Helferaufgaben und Fahrten an einem Ort</div>
        </div>"""
    else:  # Kapitelkarte
        body = f"""
        <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:30px;text-align:center">
          <div class="eyebrow">Neues Kapitel</div>
          <div style="font-size:110px;font-weight:800">{html.escape(s['titel'])}</div>
          <div style="font-size:38px;color:{FLIEDER}">Trainer können hier aufhören.</div>
        </div>"""
    return f"<html><head><style>{CSS}</style></head><body><div class='bg'></div>{balls()}{body}</body></html>"


def layout(data):
    """Position des App-Bilds im 1920x1080-Rahmen."""
    if data["geraet"] == "handy":
        return {"x": 1310, "y": 66, "w": 434, "h": 940, "bezel": 16, "radius": 58}
    return {"x": 440, "y": 36, "w": 1440, "h": 810, "bezel": 6, "radius": 16}


def scene_bg_html(data, s, total):
    L = layout(data)
    handy = data["geraet"] == "handy"
    bullets = "".join(
        f'<li><span style="color:{FLIEDER};margin-right:16px">✓</span>{html.escape(b)}</li>' for b in s.get("stichpunkte", []))
    if handy:
        panel = f"""
        <div style="position:absolute;left:120px;top:110px;width:1050px">
          <div class="eyebrow">{html.escape(data['titel'].split('–')[0].strip())} · Schritt {s['kapitel']} von {total}</div>
          <div style="font-size:72px;font-weight:800;line-height:1.1;margin:26px 0 40px">{html.escape(s['titel'])}</div>
          <ul style="list-style:none;padding:0;font-size:38px;line-height:1.75;font-weight:500">{bullets}</ul>
        </div>"""
    else:
        panel = f"""
        <div style="position:absolute;left:40px;top:60px;width:370px">
          <div class="eyebrow" style="font-size:18px">Schritt {s['kapitel']} von {total}</div>
          <div style="font-size:40px;font-weight:800;line-height:1.15;margin:18px 0 26px">{html.escape(s['titel'])}</div>
          <ul style="list-style:none;padding:0;font-size:24px;line-height:1.5;font-weight:500">{''.join(
            f'<li style="margin-bottom:14px;display:flex"><span style="color:{FLIEDER};margin-right:12px">✓</span><span>{html.escape(b)}</span></li>'
            for b in s.get('stichpunkte', []))}</ul>
        </div>"""
    b = L["bezel"]
    shadow = (f'<div style="position:absolute;left:{L["x"]-b}px;top:{L["y"]-b}px;width:{L["w"]+2*b}px;height:{L["h"]+2*b}px;'
              f'border-radius:{L["radius"]}px;box-shadow:0 30px 80px rgba(0,0,0,.55);background:#000"></div>')
    return f"<html><head><style>{CSS}</style></head><body><div class='bg'></div>{balls()}{panel}{shadow}</body></html>"


def frame_html(data):
    L = layout(data)
    b = L["bezel"]
    color = "#0d0a12" if data["geraet"] == "handy" else "#2a2233"
    notch = ""
    if data["geraet"] == "handy":
        notch = (f'<div style="position:absolute;left:{L["x"] + L["w"]//2 - 60}px;top:{L["y"]+10}px;width:120px;height:30px;'
                 f'border-radius:16px;background:{color}"></div>')
    return (f"<html><head><style>{CSS} body{{background:transparent}}</style></head><body>"
            f'<div style="position:absolute;left:{L["x"]-b}px;top:{L["y"]-b}px;width:{L["w"]+2*b}px;height:{L["h"]+2*b}px;'
            f'border:{b}px solid {color};border-radius:{L["radius"]}px"></div>{notch}</body></html>')


def build_qr(url):
    import qrcode
    out = VIDEO / "build" / "qr.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img = qrcode.make(url, box_size=12, border=1)
    img.save(out)
    return out


def render_graphics(data, cfg, build):
    gdir = build / "gfx"
    gdir.mkdir(parents=True, exist_ok=True)
    total = sum(1 for s in data["szenen"] if s.get("kapitel"))
    jobs = []
    for s in data["szenen"]:
        h = gdir / f"{s['id']}.html"
        h.write_text(card_html(data, cfg, s) if s.get("karte") else scene_bg_html(data, s, total))
        jobs += [str(h), str(gdir / f"{s['id']}.png"), "0"]
    fh = gdir / "frame.html"
    fh.write_text(frame_html(data))
    jobs += [str(fh), str(gdir / "frame.png"), "1"]
    sh(["node", str(TOOLS / "render.cjs"), *jobs])


# ---------------------------------------------------------------- Schnitt
LEAD, TAIL, CARD_TAIL = 0.4, 0.7, 1.2


REC = {}  # Aufnahmen je Szene (aus recordings.json), damit keine Aktion abgeschnitten wird


def scene_length(s, durations):
    sprache = durations[s["id"]] + LEAD + (CARD_TAIL if s.get("karte") else TAIL)
    r = REC.get(s["id"])
    bild = r["length"] - 0.2 + 0.4 if r and not s.get("karte") else 0
    return round(max(sprache, bild), 2)


def compose_scenes(data, build, durations):
    rec = REC
    seg = build / "seg"
    seg.mkdir(exist_ok=True)
    L = layout(data)
    gdir = build / "gfx"
    files = []
    for i, s in enumerate(data["szenen"]):
        D = scene_length(s, durations)
        out = seg / f"{s['id']}.mp4"
        fade = f"fade=t=in:st=0:d=0.35:color={AUBERGINE},fade=t=out:st={D-0.35:.2f}:d=0.35:color={AUBERGINE}"
        if s.get("karte"):
            ffmpeg("-loop", 1, "-framerate", FPS, "-i", gdir / f"{s['id']}.png", "-t", D,
                   "-vf", f"zoompan=z='1+0.0004*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(D*FPS)+1}:s={W}x{H}:fps={FPS},{fade},format=yuv420p",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, out)
        else:
            r = rec.get(s["id"])
            if not r:
                sys.exit(f"Keine Aufnahme für {s['id']} – erst ohne --no-record bauen.")
            start = r["trimStart"] + 0.2
            fc = (f"[1:v]trim=start={start:.2f},setpts=PTS-STARTPTS,fps={FPS},scale={L['w']}:{L['h']}:flags=lanczos,"
                  f"tpad=stop_mode=clone:stop_duration={D+2}[app];"
                  f"[0:v][app]overlay={L['x']}:{L['y']}[a];[a][2:v]overlay=0:0,trim=duration={D},{fade},format=yuv420p[v]")
            ffmpeg("-loop", 1, "-framerate", FPS, "-i", gdir / f"{s['id']}.png", "-i", r["file"],
                   "-loop", 1, "-framerate", FPS, "-i", gdir / "frame.png",
                   "-filter_complex", fc, "-map", "[v]", "-t", D, "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, out)
        files.append(out)
    lst = build / "segments.txt"
    lst.write_text("".join(f"file '{f}'\n" for f in files))
    joined = build / "joined.mp4"
    ffmpeg("-f", "concat", "-safe", 0, "-i", lst, "-c", "copy", joined)
    return joined


def make_soundtrack(data, build, durations):
    parts, t = [], 0.0
    adir = build / "audio"
    for s in data["szenen"]:
        D = scene_length(s, durations)
        p = build / "audio" / f"{s['id']}-slot.wav"
        ffmpeg("-f", "lavfi", "-t", LEAD, "-i", "anullsrc=r=48000:cl=mono", "-i", adir / f"{s['id']}.wav",
               "-filter_complex", f"[0:a][1:a]concat=n=2:v=0:a=1,apad=whole_dur={D}[a]", "-map", "[a]", "-t", D, p)
        parts.append(p)
        t += D
    voice = build / "voice.wav"
    (build / "voice.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    ffmpeg("-f", "concat", "-safe", 0, "-i", build / "voice.txt", "-c", "copy", voice)

    # Selbst erzeugte, lizenzfreie Hintergrundmusik nur in Intro und Outro
    first = scene_length(data["szenen"][0], durations)
    last = scene_length(data["szenen"][-1], durations)
    total = t
    music = build / "music.wav"
    chord = "+".join(f"0.18*sin(2*PI*{f}*t)*(0.6+0.4*sin(2*PI*0.25*t))" for f in (261.63, 329.63, 392.0, 587.33))
    bass = "0.22*sin(2*PI*130.81*t)"
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{chord}+{bass}':s=48000:d={total:.2f}",
           "-af", (f"lowpass=f=1800,volume='if(lt(t,{first}),1,if(gt(t,{total-last:.2f}),1,0))':eval=frame,"
                   f"afade=t=in:d=1.5,afade=t=out:st={total-2.5:.2f}:d=2.5,volume=0.35"),
           "-ac", 1, music)
    mix = build / "mix.wav"
    ffmpeg("-i", voice, "-i", music, "-filter_complex",
           "[1:a]volume=0.5[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]", "-map", "[a]", mix)
    return mix


def ass_time(t):
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def chunks(text, maxlen):
    sentences = re.split(r"(?<=[.!?:])\s+", text.strip())
    out = []
    for sent in sentences:
        while len(sent) > maxlen:
            cut = max(sent.rfind(", ", 0, maxlen), sent.rfind(" und ", 0, maxlen), sent.rfind(" ", 0, maxlen))
            cut = cut if cut > maxlen * 0.4 else sent.rfind(" ", 0, maxlen)
            out.append(sent[:cut + (1 if sent[cut] == "," else 0)].strip())
            sent = sent[cut + 1:].strip()
        if sent:
            out.append(sent)
    return out


def make_subtitles(data, build, durations):
    handy = data["geraet"] == "handy"
    style_app = ("Style: App,Inter,44,&H00FFFFFF,&H00FFFFFF,&H00301020,&H9A1F1030,-1,0,0,0,100,100,0,0,3,14,0,1,120,800,70,1"
                 if handy else
                 "Style: App,Inter,38,&H00FFFFFF,&H00FFFFFF,&H00301020,&H9A1F1030,-1,0,0,0,100,100,0,0,3,12,0,2,440,40,48,1")
    style_card = "Style: Card,Inter,42,&H00FFFFFF,&H00FFFFFF,&H00301020,&H9A1F1030,-1,0,0,0,100,100,0,0,3,14,0,2,200,200,60,1"
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
             "MarginR, MarginV, Encoding",
             style_app, style_card, "", "[Events]",
             "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    t = 0.0
    for s in data["szenen"]:
        D = scene_length(s, durations)
        style = "Card" if s.get("karte") else "App"
        parts = chunks(s["text"], 78 if (handy or s.get("karte")) else 110)
        total_chars = sum(len(p) for p in parts)
        cur = t + LEAD
        for p in parts:
            d = durations[s["id"]] * len(p) / total_chars
            lines.append(f"Dialogue: 0,{ass_time(cur)},{ass_time(min(cur + d, t + D - 0.1))},{style},,0,0,0,,{p}")
            cur += d
        t += D
    ass = build / "untertitel.ass"
    ass.write_text("\n".join(lines) + "\n")
    return ass


def finalize(data, build, joined, mix, ass, sources):
    outdir = VIDEO / "out"
    outdir.mkdir(exist_ok=True)
    alle_eigen = all(v == "eigene Aufnahme" for v in sources.values())
    name = f"{data['id']}-{'final' if alle_eigen else 'vorschau'}.mp4"
    out = outdir / name
    ffmpeg("-i", joined, "-i", mix, "-vf", f"ass={ass}", "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "slow", "-crf", 25, "-maxrate", "2M", "-bufsize", "4M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", out)
    mb = out.stat().st_size / 1e6
    print(f"✔ {out.relative_to(ROOT)}  ({duration(out):.0f} s, {mb:.1f} MB)")
    if mb > 50:
        print("  Achtung: größer als 50 MB")
    return out


# ---------------------------------------------------------------- Texte
def write_docs():
    dreh = ["# Drehbuch – Erklärvideos TuB Helfer-Orga", "",
            "Erzeugt aus `video/scenes/*.json` mit `python3 video/tools/build.py docs`. Änderungen bitte in den JSON-Dateien machen.", ""]
    sprech = ["# Sprechtexte zum Einsprechen", "",
              "So geht's:", "",
              "1. Ruhiger Raum, Handy ca. 20 cm vor dem Mund, Sprachmemo-App.",
              "2. Pro Szene **eine eigene Datei** aufnehmen. Kurz Luft holen, dann ruhig und freundlich sprechen.",
              "3. Datei genau so benennen wie angegeben (Endung egal: .m4a, .mp3, .wav …) und in `video/audio/` legen –",
              "   oder einfach alle Dateien schicken, dann lege ich sie ab.",
              "4. Versprecher? Szene einfach komplett neu aufnehmen.", ""]
    for n in (1, 2):
        data = json.loads((VIDEO / "scenes" / f"video{n}.json").read_text())
        dreh += [f"## Video {n}: {data['titel']}", "", f"*{data['untertitel']}* – Ansicht: {'Handy' if data['geraet']=='handy' else 'PC'}", ""]
        sprech += [f"## Video {n}: {data['titel']}", ""]
        for s in data["szenen"]:
            kap = f"Schritt {s['kapitel']} – " if s.get("kapitel") else ""
            dreh += [f"### {s['id']} · {kap}{s['titel']}", ""]
            if s.get("karte"):
                dreh += [f"**Bild:** Titelkarte ({s['karte']})", ""]
            else:
                wer = {"julia": "Julia Becker (Elternteil, Testkonto)", "trainer": "Jonas Weber (Trainer, Testkonto)",
                       "admin": "Sabine Krüger (Admin, Testkonto)", None: "nicht eingeloggt"}[s.get("als")]
                dreh += [f"**Bild:** App ({wer}), Seite „{s.get('start') or 'Start'}“", "",
                         "**Einblendung:** " + " · ".join(s.get("stichpunkte", [])), ""]
            dreh += [f"**Sprechtext:** {s['text']}", ""]
            sprech += [f"### Datei `{s['id']}` – {s['titel']}", "", f"> {s['text']}", ""]
    (VIDEO / "drehbuch.md").write_text("\n".join(dreh))
    (VIDEO / "sprechtexte.md").write_text("\n".join(sprech))
    print("✔ video/drehbuch.md, video/sprechtexte.md")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", choices=["v1", "v2", "docs"])
    ap.add_argument("--no-record", action="store_true", help="vorhandene Aufnahmen wiederverwenden")
    ap.add_argument("--only", nargs="*", default=[], help="nur diese Szenen neu aufnehmen")
    a = ap.parse_args()
    if a.video == "docs":
        return write_docs()
    data, cfg = load(a.video)
    build = VIDEO / "build" / a.video
    build.mkdir(parents=True, exist_ok=True)
    durations, sources = make_audio(data, build)
    if not a.no_record:
        record(data, build, a.only)
    if (build / "recordings.json").exists():
        REC.update(json.loads((build / "recordings.json").read_text()))
    render_graphics(data, cfg, build)
    joined = compose_scenes(data, build, durations)
    mix = make_soundtrack(data, build, durations)
    ass = make_subtitles(data, build, durations)
    finalize(data, build, joined, mix, ass, sources)


if __name__ == "__main__":
    main()
