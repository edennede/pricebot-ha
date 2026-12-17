// Panneau PriceBot : ouvre une session (administrateur HA) puis affiche l'admin des bots
// dans un iframe same-origin servi par le proxy /api/pricebot/ui/.
// Transmet le mode clair / sombre de Home Assistant à la page (attribut data-theme).

const PRICEBOT_RENEW_MS = 15 * 60 * 1000;
const PRICEBOT_MENU_ICON =
  "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z";
const PRICEBOT_RELOAD_ICON =
  "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z";

class PriceBotPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._narrow = false;
    this._panel = null;
    this._rendered = false;
    this._started = false;
    this._timer = null;
    this._retried = false;
    this._currentPath = null;
    this._theme = null;
  }

  set hass(hass) {
    this._hass = hass;
    this._applyTheme();
    this._maybeStart();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this._updateMenuButton();
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    this._render();
    this._maybeStart();
    if (!this._timer) {
      this._timer = setInterval(() => this._openSession(false), PRICEBOT_RENEW_MS);
    }
  }

  disconnectedCallback() {
    if (this._timer) {
      clearInterval(this._timer);
      this._timer = null;
    }
    this._started = false;
  }

  get _base() {
    const cfg = (this._panel && this._panel.config) || {};
    return cfg.ui_base || "/api/pricebot/ui/";
  }

  _render() {
    if (this._rendered) return;
    this._rendered = true;
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: flex; flex-direction: column; height: 100vh; height: 100dvh; overflow: hidden;
                background: var(--primary-background-color); }
        header {
          display: flex; align-items: center; gap: 4px; height: 56px; min-height: 56px; padding: 0 8px 0 4px;
          background: var(--app-header-background-color, var(--primary-color));
          color: var(--app-header-text-color, var(--text-primary-color, #fff));
          border-bottom: var(--app-header-border-bottom, none);
          box-sizing: border-box;
        }
        .title { flex: 1; font-size: 20px; font-weight: 400; margin-left: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        button {
          display: inline-flex; align-items: center; justify-content: center;
          width: 48px; height: 48px; border: 0; border-radius: 50%; background: transparent;
          color: inherit; cursor: pointer; padding: 0;
        }
        button:hover { background: rgba(255, 255, 255, 0.12); }
        button[hidden] { display: none; }
        svg { width: 24px; height: 24px; fill: currentColor; }
        iframe { flex: 1 1 auto; min-height: 0; width: 100%; border: 0; display: block; background: var(--primary-background-color); }
        .msg { padding: 24px; color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, sans-serif); }
        .msg.error { color: var(--error-color, #db4437); }
      </style>
      <header>
        <button id="menu" title="Menu" hidden><svg viewBox="0 0 24 24"><path d="${PRICEBOT_MENU_ICON}"></path></svg></button>
        <div class="title">PriceBot</div>
        <button id="reload" title="Recharger"><svg viewBox="0 0 24 24"><path d="${PRICEBOT_RELOAD_ICON}"></path></svg></button>
      </header>
      <div class="msg" id="msg">Connexion aux bots…</div>
      <iframe id="frame" title="PriceBot" hidden></iframe>
    `;
    this.shadowRoot.getElementById("menu").addEventListener("click", () => {
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    });
    this.shadowRoot.getElementById("reload").addEventListener("click", () => this._openSession(true));
    this.shadowRoot.getElementById("frame").addEventListener("load", () => this._onFrameLoad());
    this._updateMenuButton();
    this._applyTheme();
  }

  _currentTheme() {
    const themes = this._hass && this._hass.themes;
    return themes && themes.darkMode ? "dark" : "light";
  }

  _applyTheme(force) {
    if (!this._rendered || !this._hass) return;
    const theme = this._currentTheme();
    if (!force && theme === this._theme) return;
    this._theme = theme;
    const frame = this.shadowRoot.getElementById("frame");
    frame.setAttribute("data-theme", theme);
    try {
      const doc = frame.contentDocument;
      if (doc && doc.documentElement) doc.documentElement.setAttribute("data-theme", theme);
    } catch (e) {
      // Page d'une autre origine : ne devrait pas arriver.
    }
  }

  _updateMenuButton() {
    if (!this._rendered) return;
    this.shadowRoot.getElementById("menu").hidden = !this._narrow;
  }

  _maybeStart() {
    if (this._started || !this._hass || !this.isConnected) return;
    this._render();
    this._started = true;
    this._openSession(true);
  }

  _showMessage(text, isError) {
    const msg = this.shadowRoot.getElementById("msg");
    msg.textContent = text;
    msg.className = "msg" + (isError ? " error" : "");
    msg.hidden = false;
  }

  async _openSession(reloadFrame) {
    if (!this._hass) return;
    try {
      await this._hass.callApi("POST", "pricebot/session");
      if (reloadFrame) this._loadFrame();
    } catch (err) {
      const detail = (err && (err.body && err.body.message)) || (err && err.message) || String(err);
      this._showMessage("Impossible d'ouvrir une session PriceBot : " + detail, true);
      this.shadowRoot.getElementById("frame").hidden = true;
    }
  }

  _loadFrame() {
    const frame = this.shadowRoot.getElementById("frame");
    const target = this._currentPath && this._currentPath.startsWith(this._base)
      ? this._currentPath
      : this._base;
    this._retried = false;
    frame.src = target;
  }

  async _onFrameLoad() {
    const frame = this.shadowRoot.getElementById("frame");
    let marker = null;
    try {
      const doc = frame.contentDocument;
      if (doc && doc.body) marker = doc.body.getAttribute("data-pricebot");
      const path = frame.contentWindow.location.pathname;
      if (path && path.startsWith(this._base)) this._currentPath = path;
    } catch (e) {
      // Page d'une autre origine : ne devrait pas arriver.
    }
    this._applyTheme(true);
    if (marker === "session-expired" && !this._retried) {
      this._retried = true;
      try {
        await this._hass.callApi("POST", "pricebot/session");
        frame.contentWindow.location.reload();
        return;
      } catch (e) {
        // On laisse la page d'erreur affichée.
      }
    }
    this.shadowRoot.getElementById("msg").hidden = true;
    frame.hidden = false;
  }
}

if (!customElements.get("pricebot-panel")) {
  customElements.define("pricebot-panel", PriceBotPanel);
}
