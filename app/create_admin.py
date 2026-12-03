# Ersten Admin anlegen (Schritt 8).
#
# Über die API kann nur ein Admin neue Admins anlegen – den allerersten
# gibt es also nur über dieses Skript. Aufruf (im Projektordner, venv aktiv):
#
#     python -m app.create_admin admin@example.com
#
# Das Passwort wird verdeckt abgefragt (es erscheint nicht auf dem Bildschirm
# und landet nicht im Befehlsverlauf).
import sys
from getpass import getpass

from sqlmodel import Session, select

from app.database import engine
from app.models import User, UserRole
from app.security import hash_password


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Aufruf: python -m app.create_admin <email>")
    email = sys.argv[1].strip().lower()

    password = getpass("Passwort (mind. 8 Zeichen): ")
    if len(password) < 8:
        sys.exit("Passwort zu kurz – mindestens 8 Zeichen.")
    if getpass("Passwort wiederholen: ") != password:
        sys.exit("Passwörter stimmen nicht überein.")

    with Session(engine) as session:
        if session.exec(select(User).where(User.email == email)).first() is not None:
            sys.exit(f"Es gibt schon ein Konto für {email}.")
        session.add(User(email=email, hashed_password=hash_password(password), role=UserRole.ADMIN))
        session.commit()
    print(f"Admin {email} angelegt. Login in /docs über den Knopf 'Authorize'.")


if __name__ == "__main__":
    main()
