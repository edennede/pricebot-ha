# PriceBot pour Home Assistant

Intégration Home Assistant qui affiche l'admin des bots **PriceBot** (surveillance Vinted, Decathlon, destinataires Telegram) dans le **menu latéral**, y compris depuis l'extérieur, sans exposer le serveur des bots sur internet.

Le navigateur ne parle qu'à Home Assistant. Home Assistant relaie les pages vers l'admin web des bots, sur le réseau local, avec un jeton machine qui n'est jamais envoyé au navigateur.

## Prérequis

- Home Assistant **2026.11** ou plus récent (Marketplace).
- L'admin web des bots en version **0.1.0** ou plus récente (en-tête `X-PriceBot-Token`, route `/api/health`).
- Home Assistant doit pouvoir joindre l'admin web (par défaut port 5000).

## Installation

[![Ouvrir dans le Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=edennede&repository=pricebot-ha&category=integration)

Ou : **Paramètres → Marketplace → Add from link**, puis `https://github.com/edennede/pricebot-ha`.

Ensuite : **Paramètres → Appareils et services → Ajouter une intégration → PriceBot**, puis indique l'hôte, le port et le jeton machine.

## Ce que fait l'intégration

- Une entrée **PriceBot** dans le menu latéral, réservée aux administrateurs.
- Un proxy authentifié `/api/pricebot/ui/…` : cookie de session de 12 h (HttpOnly, SameSite=Strict, limité à ce chemin), liste blanche de chemins, destination fixe.
- Des entités : état des deux bots, interrupteurs, crédits API du jour et du mois, prix par variante Decathlon. Le bouton « Vérifier Decathlon maintenant » consomme des crédits API ; il est désactivé par défaut.

Les entités sont actualisées toutes les 5 minutes et ne consomment aucun crédit API.

## Sécurité

- Active la double authentification sur les comptes administrateurs Home Assistant : le panneau donne accès à la configuration des bots.
- Ne publie jamais le jeton machine. Il est stocké dans la configuration de l'intégration, côté serveur.
