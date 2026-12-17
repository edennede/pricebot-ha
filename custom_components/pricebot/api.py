"""Client HTTP vers l'admin web des bots PriceBot (serveur à serveur, LAN)."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from .const import API_TIMEOUT


class PriceBotError(Exception):
    """Erreur générique PriceBot."""


class PriceBotConnectionError(PriceBotError):
    """Bots injoignables."""


class PriceBotAuthError(PriceBotError):
    """Jeton refusé."""


class PriceBotBlockedError(PriceBotError):
    """Trop d'échecs d'authentification : accès bloqué 10 minutes côté bots."""


class PriceBotClient:
    """Appels authentifiés par le jeton machine (en-tête X-PriceBot-Token)."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, token: str) -> None:
        self._session = session
        self._base = f"http://{host}:{port}/"
        self._token = token

    async def request(self, method: str, path: str, json: Any = None) -> Any:
        url = self._base + path.lstrip("/")
        try:
            async with self._session.request(
                method,
                url,
                headers={"X-PriceBot-Token": self._token, "Accept": "application/json"},
                json=json,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
            ) as resp:
                if resp.status == 401:
                    raise PriceBotAuthError("Jeton PriceBot refusé par les bots.")
                if resp.status == 429:
                    raise PriceBotBlockedError(
                        "Trop de tentatives échouées : les bots bloquent l'accès pendant 10 minutes."
                    )
                try:
                    data = await resp.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError) as exc:
                    raise PriceBotError(f"Réponse inattendue (HTTP {resp.status}).") from exc
                if resp.status >= 400:
                    msg = data.get("error") if isinstance(data, dict) else None
                    raise PriceBotError(msg or f"HTTP {resp.status}")
                return data
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            raise PriceBotConnectionError(f"Bots injoignables : {exc}") from exc

    async def health(self) -> dict:
        return await self.request("GET", "api/health")

    async def decathlon(self) -> dict:
        return await self.request("GET", "api/decathlon")

    async def set_vinted(self, on: bool) -> None:
        await self.request("POST", f"api/service/{'start' if on else 'stop'}")

    async def set_decathlon(self, on: bool) -> None:
        await self.request("PUT", "api/decathlon/settings", json={"enabled": on})

    async def decathlon_check_now(self) -> None:
        await self.request("POST", "api/decathlon/check")
