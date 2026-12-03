# Zentrale Fehlerbehandlung (Schritt 9): Sicherheitsnetze für Fehler,
# die kein Endpunkt selbst abfängt.
#
# Alle Fehler-Antworten haben dasselbe Format wie die von FastAPI:
#     {"detail": "Beschreibung"}
# So muss das Frontend nur EINE Form von Fehler verstehen.
import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger("app")


async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    """Die Datenbank hat eine Regel verletzt gesehen (unique, Fremdschlüssel …),
    die der Code nicht vorher geprüft hat -> 409 statt Absturz."""
    logger.warning("Datenbank-Konflikt bei %s %s: %s", request.method, request.url.path, exc.orig)
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Konflikt mit vorhandenen Daten"},
    )


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Jeder andere unerwartete Fehler -> 500.
    Die Details (Stacktrace) landen NUR im Server-Log, nie in der Antwort:
    Sie könnten Interna oder Daten verraten."""
    logger.exception("Unerwarteter Fehler bei %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Interner Serverfehler"},
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
