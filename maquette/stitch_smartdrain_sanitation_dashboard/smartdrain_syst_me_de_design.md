---
name: "SmartDrain — Système de design"
description: "Système de design haute lisibilité en mode clair pour la supervision des paniers de drainage urbain à Ouagadougou."
---

## Overview

SmartDrain est une interface de supervision municipale conçue pour les équipes d'assainissement de Ouagadougou. L'esthétique privilégie une clarté opérationnelle immédiate en plein soleil : fonds clairs à fort contraste, hiérarchie typographique nette, bordures franches et un bleu-vert profond comme couleur d'ancrage institutionnelle.

Le style s'inscrit dans une approche **Corporate / Modern** utilitaire : zéro ornement superflu, surfaces distinctes par tonalité et liserés fins, et une discipline stricte sur les couleurs d'état — exclusivement réservées au diagnostic des paniers, toujours accompagnées d'une icône et d'un libellé explicite.

## Colors

La palette repose sur un bleu-vert profond (`primary: #004442`, `primary-container: #0B5D5B`) qui ancre la navigation et les actions principales sans rivaliser avec les signaux d'alerte sur la carte. Les surfaces neutres (`#F8FAF9` à `#FFFFFF`) maximisent la lisibilité en extérieur.

Les quatre couleurs d'état des paniers sont strictement réservées aux marqueurs cartographiques, badges d'état et barres de remplissage, toujours associées à une icône Material Symbols et à leur libellé français exact :
- **Normal** (`normal`): vert franc (`#006D30`) sur fond vert pâle (`#DCFCE7`)
- **À surveiller** (`surveiller`): orange soutenu (`#C2410C`) sur fond abricot clair (`#FFEDD5`)
- **À vider** (`vider`): rouge alerte (`#B91C1C`) sur fond rosé clair (`#FFDAD6`)
- **Capteur muet** (`muet`): gris neutre (`#444747`) sur fond gris clair (`#E0E3E2`)

```yaml
colors:
  primary: "#004442"
  on-primary: "#FFFFFF"
  primary-container: "#0B5D5B"
  on-primary-container: "#FFFFFF"
  secondary: "#4A6362"
  on-secondary: "#FFFFFF"
  secondary-container: "#CAE5E3"
  on-secondary-container: "#061F1E"
  tertiary: "#5F2F16"
  on-tertiary: "#FFFFFF"
  tertiary-container: "#7B452A"
  on-tertiary-container: "#FFFFFF"
  error: "#B91C1C"
  on-error: "#FFFFFF"
  error-container: "#FFDAD6"
  on-error-container: "#93000B"
  background: "#F8FAF9"
  on-background: "#191C1C"
  surface: "#F8FAF9"
  surface-dim: "#D8DAD9"
  surface-bright: "#FFFFFF"
  surface-container-lowest: "#FFFFFF"
  surface-container-low: "#F2F4F3"
  surface-container: "#ECEEED"
  surface-container-high: "#E6E9E8"
  surface-container-highest: "#E0E3E2"
  on-surface: "#191C1C"
  surface-variant: "#DAE5E3"
  on-surface-variant: "#3F4948"
  outline: "#6F7978"
  outline-variant: "#BEC9C7"
  inverse-surface: "#2E3131"
  inverse-on-surface: "#EFF1F0"
  inverse-primary: "#8ED3CF"
  normal: "#006D30"
  on-normal: "#FFFFFF"
  normal-container: "#DCFCE7"
  on-normal-container: "#00210A"
  surveiller: "#C2410C"
  on-surveiller: "#FFFFFF"
  surveiller-container: "#FFEDD5"
  on-surveiller-container: "#390C00"
  vider: "#B91C1C"
  on-vider: "#FFFFFF"
  vider-container: "#FFDAD6"
  on-vider-container: "#410002"
  muet: "#444747"
  on-muet: "#FFFFFF"
  muet-container: "#E0E3E2"
  on-muet-container: "#191C1C"
```

## Typography

**Mulish** structure les titres et indicateurs chiffrés grâce à ses proportions géométriques ouvertes. **Instrument Sans** assure la lecture rapide des listes, libellés et cartes en environnement lumineux. **Spline Sans Mono** est utilisé pour les mesures télémétriques (pourcentages de remplissage, hauteur d'eau en cm, horodatages) avec alignement tabulaire (`tabular-nums`).

```yaml
typography:
  display-lg:
    fontFamily: "Mulish"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Mulish"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Mulish"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: -0.2px
  headline-md:
    fontFamily: "Mulish"
    fontSize: 20px
    fontWeight: 700
    lineHeight: 26px
    letterSpacing: -0.1px
  title-lg:
    fontFamily: "Mulish"
    fontSize: 18px
    fontWeight: 700
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 15px
    fontWeight: 500
    lineHeight: 22px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.3px
  mono-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Spline Sans Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

Sur ordinateur (`>= 1280px`), l'application adopte une grille applicative pleine hauteur composée d'une barre latérale fixe à gauche (`224px`), d'une zone centrale dominée par la carte interactive et surmontée d'un bandeau de synthèse compact, et d'un panneau latéral droit (`380px`) dédié à la liste triée par urgence. Sur tablette et mobile, la navigation latérale se replie en tiroir et la liste des paniers passe sous la carte.

L'échelle d'espacement suit un pas strict de `4px` / `8px` afin d'aligner les cartes, les barres de progression et les rangées de données sans surcharge visuelle.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 20px
```

## Elevation & Depth

La hiérarchie visuelle repose sur des **couches tonales** (`surface` `#F8FAF9` -> `surface-container-lowest` `#FFFFFF`) renforcées par des **bordures nettes à faible contraste** (`outline-variant` `#BEC9C7`, `1px`). Les ombres portées sont volontairement absentes des cartes de base pour préserver la netteté en plein jour, et réservées uniquement aux infobulles ou fiches flottantes au-dessus de la carte.

## Shapes

Les rayons d'arrondi restent contenus et techniques : `8px` par défaut pour les cartes et panneaux, `6px` pour les boutons et champs, et `9999px` (pilule) pour les badges d'état et les barres de remplissage.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 10px
  lg: 12px
  xl: 16px
  full: 9999px
```

## Motion & Micro-interaction

Les transitions sont brèves et fonctionnelles (`120ms` à `200ms`) pour signaler la sélection d'un panier sur la carte ou dans la liste sans ralentir la lecture terrain. Aucune animation en boucle ni effet décoratif.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Ton** : direct, factuel, orienté terrain et intervention municipale. Éviter les formulations marketing ou vagues.
- **Langue et casse** : 100 % français, phrase case pour les titres et boutons, majuscule initiale uniquement sur les noms propres (Ouagadougou, avenues, secteurs).
- **Terminologie fixe** : utiliser « panier » (jamais « capteur » seul sauf pour « Capteur muet »), « niveau de remplissage » (en `%`), « hauteur d'eau » (en `cm`), « dernière mise à jour » (format relatif court : `il y a 4 min`, `il y a 2 h`, `hors ligne depuis 4 h`).
- **États** : toujours afficher exactement les quatre libellés prescrits : `Normal`, `À surveiller`, `À vider`, `Capteur muet`, chacun accompagné de son icône et de sa couleur dédiée.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
