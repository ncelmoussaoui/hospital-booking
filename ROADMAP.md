# 🏥 Roadmap: Terminbuchung für Krankenhäuser

**Stand:** 03.12.2026
**Ziel:** Portfolio-Projekt, das nach jedem Meilenstein vorzeigbar ist
**Stack:** FastAPI · PostgreSQL · Docker · pgvector · LLM-Agent · React

Legende: `[x]` = erledigt ✅ · `[ ]` = offen

---

## ✅ Bereits erledigt (Grundlagen)

- [x] Projektgerüst (FastAPI, `pyproject.toml`, `.venv`, `.env`) ✅
- [x] PostgreSQL in Docker (`docker-compose.yml`, Container `hospital_db`) ✅
- [x] Datenmodelle mit SQLModel (`doctor`, `patient`, `slot`, `appointment`) ✅
- [x] Datenbank-Verbindung hergestellt ✅
  - Problem: Windows-PostgreSQL 17 und Docker belegten beide Port 5432
  - Lösung: Docker läuft jetzt auf Port **5433** (`docker-compose.yml` + `.env` angepasst)
  - Test: Tabellen wurden erfolgreich angelegt

---

## 🟢 Meilenstein 1: Backend fertig und live (13 Schritte)

*Ergebnis: Live-Link mit Swagger-Doku (`/docs`), schon vorzeigbar*

- [x] 1. Git und GitHub einrichten, erster Commit ✅
  - Privates Repo: https://github.com/ncelmoussaoui/hospital-booking (später öffentlich schalten)
- [x] 2. Alembic-Migrationen statt `create_all` ✅
  - Ordner `migrations/`, DB-Adresse kommt aus `.env` (nicht aus `alembic.ini`)
  - Bestehende (leere) Tabellen mit `alembic stamp head` übernommen
- [x] 3. Ärzte und Fachgebiete: CRUD-Endpunkte + Tests ✅
  - Fachgebiete als eigene Tabelle `specialty`, Arzt verweist per `specialty_id` darauf
  - Endpunkte in `app/routers/` (`/specialties`, `/doctors?specialty_id=…`)
  - 22 Tests mit SQLite im Arbeitsspeicher (`tests/`) – seit Schritt 6 auf Postgres umgestellt
  - Merken für Schritt 5: SQLModel verlangt Zeitangaben **mit Zeitzone** (`timezone.utc`)
- [x] 4. Patienten: CRUD-Endpunkte + Tests ✅
  - Endpunkte `/patients` in `app/routers/patients.py`, 16 neue Tests (insgesamt 38)
  - E-Mail wird geprüft (`EmailStr`, Paket `email-validator`), Geburtsdatum nicht in der Zukunft
  - Versichertennummer eindeutig (409), Patient mit Terminen nicht löschbar (409)
  - Fehler behoben: `Appointment.created_at` jetzt mit Zeitzone (UTC)
- [x] 5. Termin-Slots anlegen und freie Termine anzeigen + Tests ✅
  - Endpunkte `/slots` in `app/routers/slots.py`, 23 neue Tests (insgesamt 61)
  - Freie Termine suchen: `/slots?doctor_id=1&status=available&start_from=…&start_until=…`
  - Zeiten nur MIT Zeitzone (sonst 422), Speicherung und Antwort in UTC
  - Überschneidungs-Schutz pro Arzt (409): `A.start < B.end UND A.end > B.start`
  - Gebuchter Slot kann nicht gelöscht werden (409)
- [x] 6. ⭐ Buchung + Doppelbuchungsschutz + Test für gleichzeitige Buchungen ✅
  - Endpunkte `/appointments` in `app/routers/appointments.py` (buchen, auflisten, einzeln holen)
  - Zwei Sicherungen: `SELECT … FOR UPDATE` (Slot sperren) + `unique` auf `appointment.slot_id`
  - Test: 10 gleichzeitige Buchungen auf einen Slot → genau 1× 201, 9× 409
    (Gegenprobe gemacht: ohne Sicherungen wird der Test rot)
  - Tests laufen jetzt gegen echtes Postgres (Datenbank `hospital_test`, wird automatisch
    angelegt) → **Docker muss für `pytest` laufen**. Insgesamt 72 Tests.
- [x] 7. Termine stornieren und umbuchen ✅
  - `POST /appointments/{id}/cancel` → Termin „cancelled“, Slot wieder frei
  - `POST /appointments/{id}/reschedule` mit `{"slot_id": …}` → gleicher Termin, neuer Slot
  - Nur geplante Termine in der Zukunft sind änderbar (sonst 409)
  - Migration: partieller Unique-Index `uq_appointment_active_slot`
    (pro Slot höchstens EIN nicht-stornierter Termin) → stornierte Slots wieder buchbar
  - 13 neue Tests (insgesamt 85), inkl. 10 gleichzeitige Umbuchungen auf einen Slot
- [x] 8. Login und Rollen (Patient, Arzt, Admin) mit JWT und gehashten Passwörtern ✅
  - Tabelle `user_account` (Migration), Passwörter als Argon2-Hash, Token mit PyJWT
  - `/auth/register` (Patient), `/auth/token` (Login), `/auth/me`, `/auth/users` (nur Admin)
  - Öffentlich: Fachgebiete, Ärzte, freie Slots ansehen
  - Patient: nur eigene Daten + Termine · Arzt: eigene Slots, Termine und nur SEINE Patienten
  - Erster Admin: `python -m app.create_admin admin@example.com`
  - Geheimer Schlüssel `JWT_SECRET_KEY` in `.env` (nicht auf GitHub!)
  - 33 neue Tests (insgesamt 118), Gegenprobe: 5 ausgebaute Prüfungen → jedes Mal rot
- [x] 9. Fehlerbehandlung, Validierung, Testdaten-Skript (Seed) ✅
  - Zentrale Fehler-Handler (`app/errors.py`): unerwartete Fehler → 500 als JSON ohne Interna,
    übersehene DB-Konflikte → 409
  - SQL-Log standardmäßig aus (Datenschutz), einschaltbar mit `SQL_ECHO=true` in `.env`
  - Strengere Prüfungen: Leerzeichen am Rand weg, Geburtsdatum ab 1900, Telefonformat,
    Versichertennummer vereinheitlicht, Slot 5 Min. bis 8 Std.
  - Seed: `python -m app.seed` → 6 Fachgebiete, 8 Ärzte, 5 Patienten, 240 Slots, 5 Termine,
    Demo-Passwort `demo1234` (mit `--reset`: vorher alles außer Admins löschen)
  - 25 neue Tests (insgesamt 143)
- [x] 10. CI mit GitHub Actions (Tests bei jedem Push) ✅
  - `.github/workflows/tests.yml`: bei jedem Push auf `main` und bei Pull Requests
  - Eigene PostgreSQL im CI-Lauf, Pakete genau nach `uv.lock`
  - Migrationen werden geprüft: hoch → ganz runter → hoch → `alembic check`
  - `JWT_SECRET_KEY` wird pro Lauf zufällig erzeugt (nichts Geheimes im Repo)
  - Ergebnis ansehen: GitHub → Reiter „Actions“ oder `gh run list`
- [x] 11. Dockerfile fürs Backend, Backend + DB zusammen in `docker-compose` ✅
  - `Dockerfile` (zwei Stufen, läuft als Benutzer `appuser` statt root, Healthcheck auf `/health`)
  - Beim Start laufen automatisch die Migrationen (`alembic upgrade head`), Port über `PORT`
  - `.dockerignore`: `.env`, Screenshots und Tests kommen NICHT ins Image
  - `docker-compose.yml`: neuer Dienst `api` im Profil `app` → `docker compose up -d`
    startet weiter nur die Datenbank
  - CI baut und startet das Image jetzt bei jedem Push (Job `docker`)
- [x] **12. ⭐ Deployment → Live-Link** ✅
  - 🌐 **Live:** https://hospital-booking-1sag.onrender.com/docs
  - App bei **Render** (Free, Docker) + Datenbank bei **Neon** (Free, PostgreSQL 18), beide Frankfurt
    (Render-eigene Gratis-DB wird nach 30 Tagen gelöscht → nicht geeignet)
  - Code fürs Internet: Datenbank-Adressen von Hostern werden automatisch umgewandelt,
    Verbindungsprüfung (`pool_pre_ping`), Proxy-Header, Demo-Hinweis in `/docs`,
    `JWT_SECRET_KEY` mind. 32 Zeichen, `python -m app.seed --days 20`
  - Live geprüft: Health, Demo-Logins (Patient + Ärztin), Rollen (403), HTTP → HTTPS
  - Anleitung und Pflege: **`DEPLOYMENT.md`**
  - Gelernt: Geheimnisse nur über die Zwischenablage (`| Set-Clipboard`, `Get-Clipboard`),
    nie auf Screenshots; nach „Reset password“ die neue Adresse auch bei Render eintragen
- [x] 13. README v1: Architektur-Diagramm, Live-Link, Startanleitung, Datenschutz-Hinweis ✅
  - `README.md` auf **Englisch** (Visitenkarte für Recruiter): Live-Demo mit Demo-Logins,
    Doppelbuchungsschutz als Ablauf-Diagramm, Architektur- und Datenmodell-Diagramm (Mermaid),
    Schnellstart mit Docker, Datenschutz & Sicherheit, CI-Abzeichen
  - Lizenz: **MIT** (`LICENSE`)
  - Vor dem Veröffentlichen geprüft: keine Geheimnisse in der ganzen Git-Geschichte
  - Neue Commits mit anonymer GitHub-E-Mail (`…@users.noreply.github.com`)
  - Repo ist jetzt **öffentlich** 🎉

**🏁 Meilenstein 1 geschafft: bewerbungsreif!**

---

## 🎨 Meilenstein 2: React-Frontend (6 Schritte)

*Ergebnis: klickbare App für Recruiter und Kunden*

- [x] 14. Vite-Setup, Ordnerstruktur, API-Anbindung ans Backend (keine Mock-Daten) ✅
  - Ordner `frontend/`: React 19 + **TypeScript** + Vite 8 (Anleitung: `frontend/README.md`)
  - Ordnerstruktur: `api/` (Anbindung), `hooks/` (Daten laden), `components/`, `pages/`, `test/`
  - `api/client.ts`: EINE Stelle für alle API-Aufrufe, Fehler als `ApiError` mit HTTP-Status
  - Daten laden mit **TanStack Query** (Laden, Fehler, Zwischenspeichern)
  - Startseite zeigt echte Fachgebiete + Ärzte aus der API, mit „Erneut versuchen“ bei Fehlern
  - Backend: **CORS** erlaubt Aufrufe vom Frontend (`CORS_ORIGINS`, Standard `localhost:5173`)
  - Tests: 9 Frontend-Tests (Vitest), 6 neue Backend-Tests (insgesamt 154)
  - CI: neuer Job `frontend` (Lint, Tests, TypeScript + Build)
  - ⚠️ Alles mit `VITE_` landet im Browser → nie Geheimnisse in Frontend-`.env`-Dateien
- [ ] 15. Layout (Header, Footer) + Ärzteliste mit Filter und Suche 👉 *Hier geht es weiter*
- [ ] 16. Arzt-Detailansicht + Terminauswahl (Kalender)
- [ ] 17. Login und Registrierung
- [ ] 18. Buchungsformular, Bestätigung, „Meine Termine“ mit Stornieren
- [ ] 19. Styling, mobile Ansicht, Frontend deployen, Screenshots ins README

---

## 🧠 Meilenstein 3: KI (4 Schritte)

*Ergebnis: das Extra, das dich von anderen abhebt*

- [ ] 20. pgvector aktivieren, Embeddings für Fachgebiete
- [ ] 21. Endpunkt „Symptome → passendes Fachgebiet vorschlagen“ (Hinweis: **keine Diagnose**)
- [ ] 22. KI-Agent mit Tool-Calling: Ärzte suchen, freie Termine prüfen, buchen (erst nach Bestätigung durch den Nutzer)
- [ ] 23. Chat im Frontend, Tests, Deployment, README final mit Demo-GIF oder -Video

---

## 📌 Arbeitsregeln

- Ein Schritt = ein Commit auf GitHub
- Tests direkt in jedem Schritt schreiben, nicht erst am Ende
- Nach Schritt 13 ist das Projekt schon bewerbungsreif, alles danach ist Bonus
- Datenschutz: nur Testdaten verwenden, nie echte Patientendaten

## 🛠️ Nützliche Befehle

```powershell
# Umgebung aktivieren
.\.venv\Scripts\Activate.ps1

# Datenbank starten / Status prüfen
docker compose up -d
docker compose ps

# App + Datenbank komplett in Docker (baut das Image neu) / App-Container stoppen
docker compose --profile app up -d --build
docker compose --profile app stop api

# Datenbank auf den neuesten Stand bringen (Tabellen anlegen/ändern)
alembic upgrade head

# Nach einer Änderung an den Models: neue Migration erzeugen
alembic revision --autogenerate -m "Was hat sich geändert"

# Welche Migration ist aktiv? / Passen Models und DB zusammen?
alembic current
alembic check

# Server starten (danach im Browser: http://127.0.0.1:8000/docs)
uvicorn app.main:app --reload

# Tests ausführen (seit Schritt 6: Docker muss laufen, Test-DB "hospital_test")
pytest -v

# Ersten Admin anlegen (Passwort wird verdeckt abgefragt)
python -m app.create_admin admin@example.com

# Beispieldaten anlegen (Demo-Passwort: demo1234) / alles neu (Admins bleiben)
python -m app.seed
python -m app.seed --reset

# Frontend (Schritt 14) – Backend muss laufen, dann: http://localhost:5173
cd frontend
npm run dev
npm test

# Wer belegt einen Port?
Get-NetTCPConnection -LocalPort 5433 -State Listen
```
