# 🚀 Deployment: die API live ins Internet bringen (Schritt 12)

**Aufbau:** App bei **Render** (kostenlos, Docker) + Datenbank bei **Neon** (kostenlos, PostgreSQL).
Beide in **Frankfurt** (EU – wichtig für den Datenschutz).

```
Besucher ──HTTPS──▶ Render (unser Docker-Image) ──verschlüsselt──▶ Neon (PostgreSQL)
```

**Gut zu wissen (kostenlose Pläne):**
- Render-App „schläft“ nach 15 Minuten ohne Besucher. Der erste Aufruf danach dauert ca. 30–60 Sekunden.
- Neon-Datenbank „schläft“ nach 5 Minuten und wacht in unter 1 Sekunde wieder auf.
- Die Live-Version ist eine **Demo** (`APP_ENV=demo`): nur ausgedachte Daten!

> ⚠️ **Geheimnisse nie weitergeben:** Die Neon-Adresse enthält ein Passwort, der `JWT_SECRET_KEY`
> ist der Generalschlüssel für alle Logins. Beides nur bei Render eintragen – nicht auf GitHub,
> nicht in Chats, nicht in Screenshots.

---

## Teil A: Datenbank bei Neon anlegen

1. https://neon.com öffnen → **Sign up** → **mit GitHub anmelden**
2. Neues Projekt anlegen:
   - **Project name:** `hospital-booking`
   - **Postgres version:** 16 (wie lokal in Docker), falls auswählbar
   - **Region:** **AWS Europe Central 1 (Frankfurt)**
3. Im Projekt auf **Connect** klicken:
   - **Connection pooling** auf **aus** stellen (wir brauchen die direkte Verbindung)
   - Die Adresse kopieren. Sie sieht so aus:
     `postgresql://neondb_owner:XXXX@ep-....eu-central-1.aws.neon.tech/neondb?sslmode=require...`
   - Vorerst in einen Texteditor einfügen (nicht speichern, nicht teilen)

## Teil B: App bei Render anlegen

1. Einen **neuen geheimen Schlüssel** erzeugen (NICHT den aus deiner `.env` nehmen –
   lokal und live sollen verschiedene Schlüssel haben). Erst kurz bevor du ihn bei Render
   einfügst – er geht direkt in die Zwischenablage und erscheint nicht auf dem Bildschirm:
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))" | Set-Clipboard
   ```
2. https://render.com öffnen → **Get Started** → **mit GitHub anmelden**
3. **+ New** → **Web Service** → GitHub verbinden → Zugriff erlauben:
   **Only select repositories** → `hospital-booking` auswählen
4. Einstellungen:

   | Feld | Wert |
   |---|---|
   | Name | `hospital-booking` (ergibt die Adresse `hospital-booking-….onrender.com`) |
   | Region | **Frankfurt (EU Central)** |
   | Branch | `main` |
   | Language / Runtime | **Docker** (erkennt Render am `Dockerfile`) |
   | Instance Type | **Free** |

5. **Environment Variables** – drei Einträge:

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | die Neon-Adresse aus Teil A |
   | `JWT_SECRET_KEY` | der neue Schlüssel aus Schritt B1 |
   | `APP_ENV` | `demo` |

   (`PORT` setzt Render selbst – nicht eintragen.)
6. Unter **Advanced**: **Health Check Path** = `/health`
7. **Deploy Web Service** klicken → in den **Logs** zuschauen. Gut ist:
   ```
   Running upgrade  -> 1e1749a075ca ...       (Migrationen legen die Tabellen an)
   Application startup complete.
   ```
   Oben steht dann die Adresse, z. B. `https://hospital-booking-xyz.onrender.com`

8. Testen: `https://<deine-adresse>/docs` öffnen (erster Aufruf kann bis zu 1 Minute dauern)

## Teil C: Admin + Demo-Daten in die Live-Datenbank

Das machst du **von deinem PC aus** – das Skript verbindet sich direkt mit Neon.

> ⚠️ Dafür ein **NEUES PowerShell-Fenster** öffnen und es danach **schließen**!
> Solange `$env:DATABASE_URL` gesetzt ist, gehen ALLE Befehle in diesem Fenster an die
> Live-Datenbank statt an deine lokale.

```powershell
cd C:\Users\x\Desktop\hospital-booking
.\.venv\Scripts\Activate.ps1

$env:APP_ENV = "demo"

# Bei Neon: Connect -> Pooling AUS -> "Copy snippet", danach nichts anderes kopieren
$env:DATABASE_URL = Get-Clipboard      # Adresse nicht abtippen -> Passwort nie auf dem Bildschirm

# Kontrolle: muss ep-....neon.tech zeigen (ohne "-pooler"), NICHT localhost
python -c "from app.config import settings; from sqlalchemy import make_url; print('Ziel:', make_url(settings.DATABASE_URL).host)"

python -m app.create_admin deine-admin@example.com   # starkes Passwort wählen!
python -m app.seed --days 20                         # Demo-Daten für ca. 4 Wochen

exit   # Fenster schließen -> die Live-Adresse ist wieder vergessen
```

Danach in `/docs` mit `max.mustermann@example.com` / `demo1234` einloggen – fertig. 🎉

## Später: Updates und Pflege

- **Neue Version live stellen:** einfach `git push`. Render baut das Image neu und
  startet es; neue Migrationen laufen beim Start automatisch.
- **Demo-Termine aufgebraucht / abgelaufen?** Teil C wiederholen, aber mit
  `python -m app.seed --reset --days 20` (Admin-Konten bleiben erhalten).
- **Probleme?** Render → dein Service → **Logs**.

## Fehlerhilfe

| Meldung / Zeichen | Ursache | Lösung |
|---|---|---|
| Seite lädt ewig, Render zeigt „Needs attention“ | App startet nicht | Render → **Logs** lesen |
| `password authentication failed for user 'neondb_owner'` | altes oder falsches Passwort | Neon-Adresse neu kopieren, bei Render unter **Environment** ersetzen → **Save, rebuild and deploy** |
| `Network is unreachable` bei `2a05:…`-Adressen | Render hat kein IPv6 | harmlos, ignorieren |
| `Ziel: localhost` bei der Kontrolle | `$env:DATABASE_URL` nicht gesetzt | `$env:DATABASE_URL = Get-Clipboard` |
| `Ziel: …-pooler…` | Pooling bei Neon wieder an | Schalter auf grau, neu kopieren |
| `Could not parse SQLAlchemy URL` | etwas anderes in der Zwischenablage (z. B. Screenshot) | bei Neon neu kopieren, direkt danach `Get-Clipboard` |

> 🔑 **Passwort gesehen worden (Chat, Screenshot)?** Bei Neon unter Connect → **Reset password**,
> dann die neue Adresse **sofort auch bei Render** eintragen – sonst startet die App nicht mehr.
