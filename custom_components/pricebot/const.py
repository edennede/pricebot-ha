"""Constantes de l'intégration PriceBot."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "pricebot"
VERSION = "0.1.5"

CONF_TOKEN = "token"
DEFAULT_PORT = 5000

# Panneau (menu latéral)
PANEL_URL_PATH = "pricebot"
PANEL_COMPONENT = "pricebot-panel"
PANEL_TITLE = "PriceBot"
PANEL_ICON = "pricebot:radar"   # icône du jeu pricebot (frontend/pricebot-iconset.js)
PANEL_STATIC_URL = "/pricebot_static"
ICONSET_URL = f"{PANEL_STATIC_URL}/pricebot-iconset.js"

# Session + proxy
SESSION_URL = "/api/pricebot/session"
UI_PREFIX = "/api/pricebot/ui"
COOKIE_NAME = "pricebot_session"
SESSION_TTL = 12 * 3600          # secondes
MAX_SESSIONS = 50
MAX_REQUEST_BYTES = 1_000_000
MAX_RESPONSE_BYTES = 5_000_000
PROXY_TIMEOUT = 70               # « Analyser » (api.sh) peut prendre jusqu'à 40 s

# Entités
UPDATE_INTERVAL = timedelta(minutes=5)
API_TIMEOUT = 20

DATA_SESSIONS = "sessions"
DATA_TARGET = "target"
