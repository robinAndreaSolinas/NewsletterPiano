"""
Pubblicazione sotto un prefisso di percorso dietro proxy.

Il dominio robinweb.it scade: l'app risponde anche sotto
``https://dashboard.qntech.it/newsletterpiano-0a6e6710/``. Traefik toglie il prefisso
e lo passa nell'header ``X-Forwarded-Prefix``: qui lo usiamo come ``SCRIPT_NAME``,
così ``reverse()``, i redirect, l'admin e i link assoluti lo includono (in https, da ``X-Forwarded-Proto``).

Sono accettati solo i prefissi elencati in ``FORWARDED_PREFIXES`` (separati da virgola),
per non far scegliere il prefisso a chi manda la richiesta.
"""
import os

from django.contrib.staticfiles.storage import StaticFilesStorage
from django.urls import get_script_prefix


def _allowed_prefixes() -> set[str]:
    raw = os.getenv("FORWARDED_PREFIXES", "")
    return {"/" + p.strip().strip("/") for p in raw.split(",") if p.strip().strip("/")}


def forwarded_prefix_middleware(app):
    """Middleware WSGI: imposta SCRIPT_NAME dall'header X-Forwarded-Prefix, se ammesso."""
    allowed = _allowed_prefixes()

    def wrapper(environ, start_response):
        prefix = environ.get("HTTP_X_FORWARDED_PREFIX", "").rstrip("/")
        if prefix and prefix in allowed:
            environ["SCRIPT_NAME"] = prefix
            # Dietro il proxy (nginx → Traefik) la richiesta originale è in https: senza questo i link assoluti
            # (es. il "next" della paginazione) uscirebbero in http e i client li scarterebbero.
            proto = environ.get("HTTP_X_FORWARDED_PROTO", "").split(",")[0].strip().lower()
            if proto == "https":
                environ["wsgi.url_scheme"] = "https"
        return app(environ, start_response)

    return wrapper if allowed else app


class PrefixedStaticFilesStorage(StaticFilesStorage):
    """URL dei file statici con il prefisso della richiesta corrente (STATIC_URL assoluto)."""

    def url(self, name):
        url = super().url(name)
        prefix = get_script_prefix().rstrip("/")
        if prefix and url.startswith("/") and not url.startswith(prefix + "/"):
            url = prefix + url
        return url
