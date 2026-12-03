# Sicherheits-Werkzeuge (Schritt 8): Passwörter hashen und JWT-Tokens erstellen/prüfen.
#
# Passwort-Hash (Argon2):
#   Aus "geheim123" wird z. B. "$argon2id$v=19$m=65536,t=3,p=4$...". Man kann den Hash
#   NICHT zurückrechnen. Beim Login wird das eingegebene Passwort erneut gehasht
#   und verglichen. Wird die Datenbank gestohlen, sind die Passwörter trotzdem sicher.
#
# JWT-Token ("JSON Web Token"):
#   Nach dem Login bekommt der Client ein Token, z. B. "eyJhbGciOi...".
#   Darin steht, WER man ist (sub = Benutzer-id) und bis WANN es gilt (exp).
#   Der Server unterschreibt es mit JWT_SECRET_KEY. Ändert jemand das Token,
#   passt die Unterschrift nicht mehr -> ungültig.
#   Achtung: Der Inhalt ist NICHT verschlüsselt, nur unterschrieben – also keine
#   Geheimnisse hineinschreiben.
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import settings

password_hash = PasswordHash.recommended()  # Argon2 mit empfohlenen Einstellungen


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: int, expires_in: timedelta | None = None) -> str:
    """Erstellt ein unterschriebenes Token für den Benutzer mit dieser id."""
    if expires_in is None:
        expires_in = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),  # "subject": für wen das Token ist (laut Standard ein Text)
        "exp": datetime.now(timezone.utc) + expires_in,  # Ablaufzeit
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def read_user_id_from_token(token: str) -> int | None:
    """Prüft Unterschrift und Ablaufzeit. Gibt die Benutzer-id zurück –
    oder None, wenn das Token kaputt, gefälscht oder abgelaufen ist."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None
