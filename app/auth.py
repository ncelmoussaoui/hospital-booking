# Wer ist eingeloggt, und darf er das? (Schritt 8)
#
# Diese Bausteine hängen die Endpunkte per Depends(...) ein:
#   CurrentUser          -> Login nötig; liefert den eingeloggten Benutzer
#   require_role(...)    -> Login nötig UND eine dieser Rollen
#   ADMIN_ONLY           -> Abkürzung für require_role(ADMIN)
#
# Statuscodes:
#   401 = nicht eingeloggt (kein, kaputtes oder abgelaufenes Token)
#   403 = eingeloggt, aber keine Berechtigung (falsche Rolle / fremde Daten)
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from app.database import get_session
from app.models import User, UserRole
from app.security import read_user_id_from_token

# Sagt FastAPI: Das Token kommt im Header "Authorization: Bearer <token>".
# tokenUrl: Dort holt man es – dadurch gibt es in /docs den Knopf "Authorize".
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    user_id = read_user_id_from_token(token)
    # Benutzer frisch aus der DB holen: So gilt eine geänderte Rolle sofort,
    # und ein gelöschtes Konto kann sich nicht mehr mit einem alten Token anmelden.
    user = session.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Nicht eingeloggt oder Token ungültig/abgelaufen",
            headers={"WWW-Authenticate": "Bearer"},  # so verlangt es der Standard
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: UserRole):
    """Erzeugt eine Prüfung: Nur Benutzer mit einer dieser Rollen kommen durch."""
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Keine Berechtigung")
        return user
    return check


ADMIN_ONLY = Depends(require_role(UserRole.ADMIN))


def forbidden() -> HTTPException:
    """Für Prüfungen im Endpunkt selbst, z. B. 'fremder Termin'."""
    return HTTPException(status.HTTP_403_FORBIDDEN, "Keine Berechtigung")
