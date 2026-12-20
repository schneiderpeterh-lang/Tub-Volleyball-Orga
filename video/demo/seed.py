"""Erfundene Demodaten für die Video-Aufnahmen der TuB Helfer-Orga.

NUR gegen eine leere Test-Datenbank ausführen – niemals gegen die echte Datenbank!
Alle Namen sind frei erfunden.

Aufruf:  python video/demo/seed.py "postgresql://postgres@localhost:5433/tubdemo"
Die Tabellen legt die App beim ersten Start selbst an (vorher einmal `streamlit run app.py` öffnen).
"""
import datetime as dt
import hashlib
import secrets
import sys

from sqlalchemy import create_engine, text

DEMO_PASSWORT = "Demo-Passwort-2027"
PW_ITERATIONS = 600_000


def hash_password(pw: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), PW_ITERATIONS)
    return f"pbkdf2_sha256${PW_ITERATIONS}${salt}${h.hex()}"


def main(db_url: str):
    if "supabase" in db_url or "pooler" in db_url:
        sys.exit("Abbruch: Das sieht nach der echten Datenbank aus. Nur mit einer Test-Datenbank verwenden!")
    engine = create_engine(db_url.replace("postgresql://", "postgresql+psycopg2://", 1))

    # Spieltage ab dem ersten Samstag, der mindestens 20 Tage in der Zukunft liegt
    heute = dt.date.today()
    erster = heute + dt.timedelta(days=20)
    sa = erster + dt.timedelta(days=(5 - erster.weekday()) % 7)
    d = lambda tage, zeit: f"{(sa + dt.timedelta(days=tage)).strftime('%d.%m.%Y')} {zeit}"

    pw = hash_password(DEMO_PASSWORT)

    with engine.begin() as c:
        if c.execute(text("SELECT COUNT(*) FROM users")).scalar():
            sys.exit("Abbruch: Die Datenbank ist nicht leer.")

        def user(name, email, rolle, team, parent=None):
            return c.execute(text("""
                INSERT INTO users (name, email, password_hash, rolle, dsgvo_akzeptiert, dsgvo_zeitpunkt, team, parent_id)
                VALUES (:n, :e, :h, :r, 1, NOW(), :t, :p) RETURNING user_id
            """), {"n": name, "e": email, "h": pw, "r": rolle, "t": team, "p": parent}).scalar()

        admin = user("Sabine Krüger", "admin@demo.tub", "Admin", "Kein Team")
        orga = user("Petra Lange", "orga@demo.tub", "Organisator", "Kein Team")
        trainer = user("Jonas Weber", "trainer@demo.tub", "Trainer", "U14")
        julia = user("Julia Becker", "julia@demo.tub", "Elternteil", "U14")
        thomas = user("Thomas Schulte", "thomas@demo.tub", "Elternteil", "U14")
        anna = user("Anna Hoffmann", "anna@demo.tub", "Elternteil", "U14")
        markus = user("Markus Wolf", "markus@demo.tub", "Elternteil", "U14, U16")
        sandra = user("Sandra Klein", "sandra@demo.tub", "Elternteil", "U16")
        lukas = user("Lukas Brandt", "lukas@demo.tub", "Spieler", "U18")

        kinder = {}
        for name, eltern in [("Mia Becker", julia), ("Ben Schulte", thomas), ("Lena Hoffmann", anna),
                             ("Paul Wolf", markus), ("Emma Klein", sandra)]:
            team = "U16" if eltern == sandra else "U14"
            kid = c.execute(text("""
                INSERT INTO users (name, email, password_hash, rolle, dsgvo_akzeptiert, dsgvo_zeitpunkt, parent_id, team)
                VALUES (:n, :e, :h, 'Kind', 1, NOW(), :p, :t) RETURNING user_id
            """), {"n": name, "e": f"kind_{secrets.token_hex(4)}@tub.lokal", "h": pw, "p": eltern, "t": team}).scalar()
            c.execute(text("INSERT INTO parent_child (parent_id, child_id) VALUES (:p, :c)"), {"p": eltern, "c": kid})
            kinder[name] = kid

        def event(titel, start, ort, teams):
            return c.execute(text("""
                INSERT INTO events (titel, start_zeit, ende_zeit, ort, betroffene_teams)
                VALUES (:t, :s, '', :o, :teams) RETURNING event_id
            """), {"t": titel, "s": start, "o": ort, "teams": teams}).scalar()

        def task(kat, beschr, max_h, punkte, start, teams, ev=None, von=None):
            return c.execute(text("""
                INSERT INTO tasks (kategorie, beschreibung, max_helfer, punkte, start_zeit, betroffene_teams, event_id, erstellt_von)
                VALUES (:k, :b, :m, :p, :s, :t, :e, :v) RETURNING task_id
            """), {"k": kat, "b": beschr, "m": max_h, "p": punkte, "s": start, "t": teams, "e": ev, "v": von}).scalar()

        def assign(t, u, kommentar=None):
            c.execute(text("INSERT INTO task_assignments (task_id, user_id, kommentar) VALUES (:t, :u, :k)"),
                      {"t": t, "u": u, "k": kommentar})

        def attend(e, u, status):
            c.execute(text("INSERT INTO event_attendance (event_id, user_id, status) VALUES (:e, :u, :s)"),
                      {"e": e, "u": u, "s": status})

        # --- U14: Heimspieltag, Auswärtsspiel, zweiter Heimspieltag ---
        heim = event("TuB Bocholt U14 vs. SV Rhede", d(0, "10:00"), "Sporthalle Mussum, Bocholt", "U14")
        t_cat = task("Catering", "Kuchen und Getränke für die Cafeteria", 3, 2, d(0, "10:00"), "U14", heim, trainer)
        t_auf = task("Aufbau/Abbau", "Netze aufbauen ab 9:15 Uhr, nach dem Spiel abbauen", 4, 1, d(0, "10:00"), "U14", heim, trainer)
        t_sr = task("Schiedsgericht", "Wir stellen das Schiedsgericht für dieses Spiel.", 2, 2, d(0, "10:00"), "U14", heim)
        assign(t_cat, thomas, "Marmorkuchen")
        assign(t_auf, markus)
        assign(t_auf, anna)
        assign(t_sr, kinder["Ben Schulte"])

        aus = event("SC Borken vs. TuB Bocholt U14", d(7, "14:00"), "Mergelsberg-Halle, Borken", "U14")
        t_fahr = task("Fahrdienst", "Abfahrt 12:45 Uhr am Parkplatz Sporthalle Mussum", 3, 1, d(7, "14:00"), "U14", aus, trainer)
        assign(t_fahr, anna, "(3 freie Plätze)")

        heim2 = event("TuB Bocholt U14 vs. TV Isselburg", d(21, "11:00"), "Sporthalle Mussum, Bocholt", "U14")
        task("Catering", "Waffeln backen für die Cafeteria", 2, 2, d(21, "11:00"), "U14", heim2, trainer)
        task("Aufbau/Abbau", "Netze und Bänke", 3, 1, d(21, "11:00"), "U14", heim2, trainer)

        # Schiedsgericht bei einem fremden Spiel (wie aus dem SAMS-Import)
        sr = event("VC Bottrop U14 vs. DJK Coesfeld U14", d(14, "15:00"), "Sporthalle Mussum, Bocholt", "U14")
        task("Schiedsgericht", "Wir stellen das Schiedsgericht für dieses Spiel.", 2, 2, d(14, "15:00"), "U14", sr)

        # U16 und U18 (damit die Teamauswahl gefüllt ist)
        u16 = event("TuB Bocholt U16 vs. ASV Süchteln", d(1, "11:00"), "Sporthalle Mussum, Bocholt", "U16")
        t16 = task("Catering", "Getränkeverkauf", 2, 2, d(1, "11:00"), "U16", u16, admin)
        assign(t16, sandra, "Kaffee und Muffins")
        assign(t16, markus, "Brezeln")
        event("TuB Bocholt U18 vs. Moerser SC", d(0, "15:00"), "Sporthalle Mussum, Bocholt", "U18")
        event("Skurios Volley Borken vs. TuB Bocholt U18", d(14, "16:00"), "Borken", "U18")

        # Allgemeine Aufgaben ohne Spieltag
        t_putz = task("Aufbau/Abbau", "Ballwagen und Geräteraum aufräumen", 4, 1, d(-4, "18:00 Uhr"), "U14, U16", None, orga)
        assign(t_putz, markus)
        task("Trikots waschen", "Trikotsatz nach dem Heimspiel waschen", 1, 2, d(1, "12:00 Uhr"), "U14", None, trainer)
        task("Catering", "Kuchenspende für den Neujahrsempfang der Abteilung", 3, 2, d(-6, "17:00 Uhr"), "U14, U16", None, orga)

        # Rückmeldungen zum ersten Heimspieltag
        attend(heim, kinder["Ben Schulte"], "dabei")
        attend(heim, kinder["Lena Hoffmann"], "dabei")
        attend(heim, kinder["Paul Wolf"], "abgesagt")

    print(f"Demodaten angelegt. Erster Spieltag: {sa.strftime('%d.%m.%Y')}. Passwort aller Demo-Konten: {DEMO_PASSWORT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "postgresql://postgres@localhost:5433/tubdemo")
