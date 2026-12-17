// Jeu d'icônes PriceBot pour Home Assistant : « pricebot:radar » (logo radar de l'accueil).
// Utilisé par l'entrée PriceBot du menu latéral. Chargé par l'intégration (add_extra_js_url).

const PRICEBOT_ICONS = {
  radar: {
    path: "M22.8,12A10.8,10.8 0 1 1 1.2,12A10.8,10.8 0 1 1 22.8,12ZM20.9,12A8.9,8.9 0 1 0 3.1,12A8.9,8.9 0 1 0 20.9,12ZM18.6,12A6.6,6.6 0 1 1 5.4,12A6.6,6.6 0 1 1 18.6,12ZM16.7,12A4.7,4.7 0 1 0 7.3,12A4.7,4.7 0 1 0 16.7,12ZM14.3,12A2.3,2.3 0 1 1 9.7,12A2.3,2.3 0 1 1 14.3,12ZM11.33,11.33L18.03,4.63L19.37,5.97L12.67,12.67ZM20.8,5.3A2.1,2.1 0 1 1 16.6,5.3A2.1,2.1 0 1 1 20.8,5.3Z",
    keywords: ["pricebot", "radar", "prix", "vinted", "decathlon"],
  },
};

window.customIcons = window.customIcons || {};
window.customIcons["pricebot"] = {
  getIcon: async (name) => ({ path: (PRICEBOT_ICONS[name] || PRICEBOT_ICONS.radar).path }),
  getIconList: async () =>
    Object.entries(PRICEBOT_ICONS).map(([name, icon]) => ({ name, keywords: icon.keywords })),
};

// Ancien format, pour compatibilité.
window.customIconsets = window.customIconsets || {};
window.customIconsets["pricebot"] = async (name) => ({ path: (PRICEBOT_ICONS[name] || PRICEBOT_ICONS.radar).path });
