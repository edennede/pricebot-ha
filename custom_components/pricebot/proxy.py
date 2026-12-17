"""Session + proxy authentifié vers l'admin web des bots.

Le navigateur ne parle qu'à Home Assistant. Home Assistant relaie, serveur à serveur,
vers l'adresse configurée (jamais une adresse fournie par le client) en ajoutant le jeton machine.
"""

from __future__ import annotations

import asyncio
import logging
import re
import secrets
import time
from html import escape
from typing import Any
from urllib.parse import unquote

import aiohttp
from aiohttp import web
from yarl import URL

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    COOKIE_NAME,
    DATA_SESSIONS,
    DATA_TARGET,
    DOMAIN,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    MAX_SESSIONS,
    PROXY_TIMEOUT,
    SESSION_TTL,
    SESSION_URL,
    UI_PREFIX,
)

_LOGGER = logging.getLogger(__name__)

# Liste blanche des chemins relayés vers les bots.
_ALLOWED = re.compile(
    r"^(?:"
    r"|vinted|decathlon|telegram"
    r"|static/[A-Za-z0-9][A-Za-z0-9._-]*"
    r"|api/[A-Za-z0-9._~%!$&'()*+,;=:@/-]*"
    r")$"
)

# En-têtes de réponse recopiés depuis les bots (tous les autres sont retirés).
_PASS_RESPONSE_HEADERS = ("Content-Type", "Cache-Control", "Retry-After")

_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'self'; base-uri 'self'; "
    "form-action 'self'; object-src 'none'"
)

_SECURITY_HEADERS = {
    "X-Frame-Options": "SAMEORIGIN",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": _CSP,
}


def _domain_data(hass: HomeAssistant) -> dict[str, Any]:
    return hass.data.setdefault(DOMAIN, {DATA_SESSIONS: {}, DATA_TARGET: None})


def _purge_sessions(sessions: dict[str, dict[str, Any]]) -> None:
    now = time.time()
    for tok in [t for t, s in sessions.items() if s["exp"] < now]:
        sessions.pop(tok, None)
    while len(sessions) >= MAX_SESSIONS:
        oldest = min(sessions, key=lambda t: sessions[t]["exp"])
        sessions.pop(oldest, None)


async def _read_all(stream: aiohttp.StreamReader, limit: int) -> bytes | None:
    """Lit TOUT le flux (jusqu'à la fin), ou None si la limite est dépassée.

    StreamReader.read(n) ne renvoie que ce qui est déjà arrivé : il ne faut jamais s'en servir
    pour lire un corps complet, sinon les réponses découpées en plusieurs paquets sont tronquées.
    """
    chunks: list[bytes] = []
    total = 0
    async for chunk in stream.iter_chunked(65536):
        total += len(chunk)
        if total > limit:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def _is_https(request: web.Request) -> bool:
    # X-Forwarded-Proto ne sert qu'à poser l'attribut Secure : le falsifier ne donne aucun accès.
    return request.secure or request.headers.get("X-Forwarded-Proto", "").lower() == "https"


def _message_page(status: int, title: str, text: str, marker: str) -> web.Response:
    html = (
        "<!DOCTYPE html><html lang=\"fr\"><head><meta charset=\"UTF-8\">"
        f"<title>{escape(title)}</title>"
        "<style>body{font-family:system-ui,sans-serif;padding:32px;color:#333}"
        "h1{font-size:20px}</style></head>"
        f"<body data-pricebot=\"{escape(marker)}\"><h1>{escape(title)}</h1><p>{escape(text)}</p></body></html>"
    )
    return web.Response(status=status, text=html, content_type="text/html", headers=dict(_SECURITY_HEADERS))


def _error(sub: str, status: int, title: str, text: str, marker: str) -> web.Response:
    """Page HTML pour la navigation, JSON pour les appels api/... (affichés en toast par les pages)."""
    if sub.startswith("api/"):
        return web.json_response({"error": f"{title} : {text}"}, status=status, headers=dict(_SECURITY_HEADERS))
    return _message_page(status, title, text, marker)


class PriceBotSessionView(HomeAssistantView):
    """POST /api/pricebot/session : réservé aux administrateurs HA, pose le cookie de session."""

    url = SESSION_URL
    name = "api:pricebot:session"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        user = request.get("hass_user")
        if user is None or not user.is_admin:
            return self.json_message("PriceBot est réservé aux administrateurs.", 403)
        data = _domain_data(self.hass)
        if not data.get(DATA_TARGET):
            return self.json_message("L'intégration PriceBot n'est pas configurée.", 503)
        sessions = data[DATA_SESSIONS]
        _purge_sessions(sessions)
        token = secrets.token_urlsafe(32)
        sessions[token] = {"user_id": user.id, "exp": time.time() + SESSION_TTL}
        resp = self.json({"ok": True, "expires_in": SESSION_TTL})
        resp.set_cookie(
            COOKIE_NAME,
            token,
            max_age=SESSION_TTL,
            path=UI_PREFIX,
            httponly=True,
            secure=_is_https(request),
            samesite="Strict",
        )
        return resp


class PriceBotUIView(HomeAssistantView):
    """/api/pricebot/ui/<chemin> : relaie vers l'admin web des bots après vérification du cookie."""

    url = UI_PREFIX + "/{path:.*}"
    name = "api:pricebot:ui"
    # Les navigations d'un iframe ne portent pas le jeton HA : l'accès est contrôlé par le cookie
    # de session, lui-même délivré uniquement à un administrateur HA authentifié.
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, path: str) -> web.StreamResponse:
        return await self._proxy(request)

    async def post(self, request: web.Request, path: str) -> web.StreamResponse:
        return await self._proxy(request)

    async def put(self, request: web.Request, path: str) -> web.StreamResponse:
        return await self._proxy(request)

    async def delete(self, request: web.Request, path: str) -> web.StreamResponse:
        return await self._proxy(request)

    async def _check_session(self, request: web.Request) -> bool:
        data = _domain_data(self.hass)
        token = request.cookies.get(COOKIE_NAME)
        if not token:
            return False
        sess = data[DATA_SESSIONS].get(token)
        if not sess:
            return False
        if sess["exp"] < time.time():
            data[DATA_SESSIONS].pop(token, None)
            return False
        user = await self.hass.auth.async_get_user(sess["user_id"])
        if user is None or not user.is_active or not user.is_admin:
            data[DATA_SESSIONS].pop(token, None)
            return False
        return True

    async def _proxy(self, request: web.Request) -> web.StreamResponse:
        raw = request.rel_url.raw_path
        prefix = UI_PREFIX + "/"
        sub = raw[len(prefix):] if raw.startswith(prefix) else ""

        if not await self._check_session(request):
            return _error(
                sub, 401, "Session PriceBot expirée",
                "Recharge le panneau PriceBot depuis le menu de Home Assistant.", "session-expired",
            )

        target = _domain_data(self.hass).get(DATA_TARGET)
        if not target:
            return _error(sub, 503, "PriceBot non configuré", "Ajoute l'intégration PriceBot.", "not-configured")

        decoded = unquote(sub)
        if (not _ALLOWED.match(sub) or ".." in decoded or "//" in sub or "\\" in decoded
                or "\x00" in decoded):
            return _error(sub, 404, "Chemin refusé", "Cette adresse n'est pas relayée par PriceBot.", "forbidden")

        method = request.method
        body = None
        if method in ("POST", "PUT", "DELETE"):
            if request.content_length is not None and request.content_length > MAX_REQUEST_BYTES:
                return _error(sub, 413, "Requête trop volumineuse", "1 Mo maximum.", "too-large")
            body = await _read_all(request.content, MAX_REQUEST_BYTES)
            if body is None:
                return _error(sub, 413, "Requête trop volumineuse", "1 Mo maximum.", "too-large")

        url_str = f"http://{target['host']}:{target['port']}/{sub}"
        if request.rel_url.raw_query_string:
            url_str += "?" + request.rel_url.raw_query_string
        url = URL(url_str, encoded=True)

        headers = {
            "X-PriceBot-Token": target["token"],
            "Accept": request.headers.get("Accept", "*/*"),
        }
        if request.headers.get("Content-Type"):
            headers["Content-Type"] = request.headers["Content-Type"]

        session = async_get_clientsession(self.hass)
        try:
            async with session.request(
                method,
                url,
                headers=headers,
                data=body if body else None,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=PROXY_TIMEOUT),
            ) as resp:
                content = await _read_all(resp.content, MAX_RESPONSE_BYTES)
                if content is None:
                    return _error(sub, 502, "Réponse trop volumineuse", "Réponse des bots refusée.", "too-large")
                status = resp.status
                resp_headers = resp.headers
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            _LOGGER.warning("PriceBot : bots injoignables (%s)", exc)
            return _error(
                sub, 502, "Bots injoignables",
                "Le conteneur vinted-bot ne répond pas. Vérifie que le service vinted-web tourne.", "unreachable",
            )

        if status == 401:
            # Jeton refusé par les bots : ne jamais relayer le défi Basic (pas de popup navigateur).
            _LOGGER.error("PriceBot : le jeton configuré est refusé par les bots")
            return _error(
                sub, 502, "Jeton refusé",
                "Les bots refusent le jeton configuré dans l'intégration PriceBot.", "bad-token",
            )

        out_headers = {k: resp_headers[k] for k in _PASS_RESPONSE_HEADERS if k in resp_headers}
        out_headers.update(_SECURITY_HEADERS)
        location = resp_headers.get("Location")
        if location:
            if location.startswith("/") and not location.startswith("//"):
                out_headers["Location"] = UI_PREFIX + location
            elif "://" not in location and not location.startswith("//"):
                out_headers["Location"] = location
            # Redirection absolue vers un autre site : ignorée.
        return web.Response(status=status, body=content, headers=out_headers)
