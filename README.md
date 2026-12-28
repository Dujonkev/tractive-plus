<p align="center"><img src="custom_components/tractive_plus/brand/logo.png" alt="Tractive Plus" width="340"></p>

<h1 align="center">🐶 Tractive Plus</h1>

<p align="center">
  <b>Toutes les données de ton traceur Tractive dans Home Assistant.</b><br>
  Santé, sommeil, aboiements, clôtures virtuelles, batterie et abonnement : ce que l'intégration officielle n'affiche pas.
</p>

<p align="center">
  <a href="https://github.com/Dujonkev/tractive-plus/releases/latest"><img src="https://img.shields.io/github/v/release/Dujonkev/tractive-plus?label=version" alt="Dernière version"></a>
  <img src="https://img.shields.io/badge/Marketplace-officiel-41BDF5.svg" alt="Dans le Marketplace officiel">
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.2%2B-blue.svg" alt="Home Assistant 2025.2+">
  <a href="https://github.com/Dujonkev/tractive-plus/actions/workflows/validate.yaml"><img src="https://github.com/Dujonkev/tractive-plus/actions/workflows/validate.yaml/badge.svg" alt="Validation"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Dujonkev/tractive-plus" alt="Licence MIT"></a>
  <a href="https://forum.hacf.fr/t/83210"><img src="https://img.shields.io/badge/forum-HACF-18BCF2" alt="Sujet sur le forum HACF"></a>
  <a href="https://buymeacoffee.com/mrdjango"><img src="https://img.shields.io/badge/M'offrir%20un%20caf%C3%A9-FF813F?logo=buymeacoffee&logoColor=white" alt="M'offrir un café"></a>
</p>

L'intégration officielle **Tractive** n'expose qu'une petite partie des données de l'API : position, batterie et quelques compteurs d'activité. **Tractive Plus** la complète avec sa propre session (les deux fonctionnent côte à côte — ou en mode autonome via les options) et publie **41 capteurs**, **5 capteurs binaires**, **3 interrupteurs de commande** (suivi en direct, LED, buzzer), la **photo de profil** de l'animal, les **événements de clôture virtuelle** et un capteur par clôture, en français et en anglais.

<p align="center"><img src="docs/apercu.png" alt="Aperçu" width="900"></p>

## Sommaire

- [Démarrage rapide](#-démarrage-rapide)
- [Entités](#-entités)
- [Configuration](#️-configuration)
- [Carte prête à l'emploi](#-carte-prête-à-lemploi)
- [Blueprints](#-blueprints)
- [Action `tractive_plus.probe`](#️-action-tractive_plusprobe)
- [Dépannage](#-dépannage)
- [Contribuer](#-contribuer)
- [Versions, avertissement et licence](#-versions-avertissement-et-licence)
- [English](#-english)

## 🚀 Démarrage rapide

1. **Installer** depuis le Marketplace : **Paramètres → Marketplace**, recherche **Tractive Plus**, installe, puis redémarre Home Assistant.
2. **Ajouter l'intégration** avec l'e-mail et le mot de passe de ton compte Tractive :

   [![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tractive_plus)

3. Coller la [carte prête à l'emploi](#-carte-prête-à-lemploi) sur un tableau de bord.

**Prérequis** : Home Assistant **2025.2 ou ultérieur** (2026.3+ pour l'affichage du logo), un compte Tractive et un traceur avec un abonnement actif.

<details>
<summary>Installation manuelle</summary>

Copie `custom_components/tractive_plus` dans `/config/custom_components/`, redémarre Home Assistant, puis ajoute l'intégration.
</details>

## 🧩 Entités

Chaque traceur apparaît comme un appareil **Tractive Plus** portant le nom de l'animal.

| Groupe | Entités |
|---|---|
| 📡 **Traceur** (16 capteurs) | Altitude, précision et source de la position (GPS / LTE / Wi-Fi), heure de la dernière position, vitesse, cap, état de la batterie, raison de l'état, statut et dernier rapport matériel, clip, température, firmware, édition matérielle, mode économie de batterie, sensibilité des clôtures |
| 🏠 **Zone d'économie d'énergie** (4 capteurs) | Zone active, type de zone prioritaire, entrée dans la zone, dernière détection |
| 💳 **Abonnement** (5 capteurs) | Statut, date de fin, jours restants, formule, périodicité |
| ❤️ **Santé et activité de l'animal** (16 capteurs) | Rythme cardiaque et respiratoire au repos, aboiements, grattage, alertes santé, progression d'objectif, minutes actives, objectif quotidien d'activité, sommeil total / jour / nuit, perturbations du sommeil, activité de l'heure, dernière synchronisation, objectifs de distance et de points |
| ✅ **Capteurs binaires** (5) | Dans une zone d'économie d'énergie, mode économie de batterie, assurance active, abonnement reconductible, phase de séparation |
| 🏠 **Distance de la maison** | Distance à vol d'oiseau en mètres, avec `bearing` (degrés) et `direction` (`n`, `ne`, `e`…) en attributs |
| 🎛️ **Commandes** (3 interrupteurs) | Suivi en direct (`live_tracking`), LED (`led_control`), Buzzer (`buzzer_control`) |
| 🖼️ **Photo de l'animal** (1 entité image) | Photo de profil de l'animal (mise en cache automatiquement) |
| 🗺️ **Clôtures virtuelles** | Un capteur de présence par clôture (« Zone Jardin »…), renommé et nettoyé automatiquement, plus une entité **événement** (`entered` / `exited`) par traceur |
| 🧭 **Mode autonome** *(optionnel)* | `device_tracker` GPS et capteur de batterie (%) activables dans les options pour fonctionner sans l'intégration Tractive officielle |

Les états de l'API (« NORMAL », « KNOWN_WIFI »…) sont traduits (« Normal », « Wi-Fi connu »…). Tous les champs ne sont pas fournis par tous les modèles de traceur ni par tous les abonnements : certains capteurs peuvent rester indisponibles.

## ⚙️ Configuration

L'intégration demande l'e-mail et le mot de passe Tractive. Les données sont rafraîchies **toutes les 2 minutes** par défaut ; les données lentes (détails, abonnement, zones) sont interrogées moins souvent.

- **Options** (**Paramètres → Appareils et services → Tractive Plus → Configurer**) :
  - **Intervalle de rafraîchissement** : de 60 à 600 secondes (120 s par défaut).
  - **Multiplicateur lent** : nombre de cycles rapides entre deux rafraîchissements lents (15 par défaut).
  - **Suivi santé (APS)** : active ou désactive les appels à l'API APS (activé par défaut).
  - **Entités autonomes** : ajoute un `device_tracker` GPS et un capteur de batterie (%) pour utiliser Tractive Plus sans l'intégration Tractive officielle (désactivé par défaut).
- **Mot de passe changé** : Home Assistant propose de le ressaisir (réauthentification).
- **Changer d'identifiants sans tout supprimer** : **Paramètres → Appareils et services → Tractive Plus → ⋮ → Reconfigurer** (le compte Tractive doit rester le même).
- **Nouvel animal** : il apparaît sans recharger l'intégration. Un traceur retiré passe « indisponible » et son appareil peut être supprimé.

> [!NOTE]
> Mise à jour depuis une version antérieure à 0.3.0 : Home Assistant demande une réauthentification. Saisis tes identifiants : entités et historique sont conservés.

## 🃏 Carte dédiée (`custom:tractive-plus-card`)

<p align="center"><img src="docs/carte.png" alt="Carte Tractive Plus, thèmes clair et sombre" width="720"></p>

Photo, distance et direction depuis la maison, activité heure par heure, sommeil, santé, et boutons **suivi en direct**, **lumière** et **son**.

La carte est fournie et chargée automatiquement par l'intégration. Tableau de bord → **Modifier** → **+ Ajouter une carte** → cherche « Tractive Plus », ou en YAML :

```yaml
type: custom:tractive-plus-card
```

Elle retrouve les entités toute seule. Avec plusieurs appareils, choisis le bon dans l'éditeur de la carte.

## 🎨 Carte prête à l'emploi

Uniquement des cartes natives de Home Assistant : rien à installer. Tableau de bord →
✏️ **Modifier** → **+ Ajouter une carte** → **Manuel**, puis colle le YAML ci-dessous
(aussi dans [`examples/carte-dashboard.yaml`](examples/carte-dashboard.yaml)).

<details>
<summary>Afficher le YAML de la carte</summary>

```yaml
# Carte « Tractive Plus » prête à l'emploi (cartes natives de Home Assistant uniquement).
# Remplace « mon_chien » par le nom de ton animal (tel qu'il apparaît dans les entités).
type: vertical-stack
cards:
  - type: heading
    heading: Mon chien
    icon: mdi:dog-side
    badges:
      - type: entity
        entity: sensor.mon_chien_etat_de_la_batterie
        show_state: true
      - type: entity
        entity: binary_sensor.mon_chien_dans_une_zone_d_economie_d_energie
        show_state: true
  - type: gauge
    entity: sensor.mon_chien_progression_de_l_objectif_d_activite
    name: Objectif d'activité du jour
    min: 0
    max: 100
    severity:
      red: 0
      yellow: 50
      green: 90
  - type: glance
    columns: 3
    entities:
      - entity: sensor.mon_chien_sommeil_total
        name: Sommeil
      - entity: sensor.mon_chien_frequence_cardiaque_au_repos
        name: Cœur
      - entity: sensor.mon_chien_frequence_respiratoire_au_repos
        name: Respiration
      - entity: sensor.mon_chien_aboiements
        name: Aboiements
      - entity: sensor.mon_chien_grattage
        name: Grattage
      - entity: sensor.mon_chien_alertes_sante
        name: Alertes
  - type: entities
    title: Traceur
    entities:
      - entity: sensor.mon_chien_zone_d_economie_d_energie
        name: Zone
      - entity: sensor.mon_chien_derniere_position
        name: Dernière position
        format: relative
      - entity: sensor.mon_chien_source_de_position
        name: Source
      - entity: sensor.mon_chien_fin_d_abonnement
        name: Fin d'abonnement
        format: date
      - entity: switch.mon_chien_suivi_en_direct
        name: Suivi en direct
      - entity: switch.mon_chien_led
        name: LED
      - entity: switch.mon_chien_buzzer
        name: Buzzer
```

</details>

**Autres cartes prêtes à l'emploi :**
- **Santé de la semaine** : sommeil et objectif d'activité jour par jour sur 7 jours, rythmes au repos, aboiements et grattage. YAML : [`examples/carte-sante-semaine.yaml`](examples/carte-sante-semaine.yaml).
- **Activité sur 24 heures** : répartition heure par heure (`hourly_distribution`) avec ApexCharts ou carte Markdown native. YAML : [`examples/carte-activite-24h.yaml`](examples/carte-activite-24h.yaml).

<details>
<summary>Variante complète avec la carte tierce Ultra Card</summary>

Une carte plus riche (activité, bien-être, traceur, historique) avec [`custom:ultra-card`](https://github.com/WJDDesigns/Ultra-Card), à installer séparément via le Marketplace. YAML : [`examples/dashboard-ultra-card.yaml`](examples/dashboard-ultra-card.yaml); remplace les identifiants d'entités par les tiens.

<p align="center"><img src="dashboard-example.png" alt="Exemple de tableau de bord Tractive Plus" width="700"></p>
</details>

## 🤖 Blueprints

| Blueprint | Rôle | Importer |
|---|---|---|
| 🚧 **Alerte sortie de clôture virtuelle** | Notification quand l'animal quitte une clôture (délai anti-fausse alerte), et au retour si tu veux | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Fsortie_cloture.yaml) |
| 🌙 **Résumé santé du soir** | Chaque soir : objectif d'activité, sommeil, rythmes au repos, aboiements et grattage | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Fresume_sante.yaml) |
| 🚨 **Alerte santé** | Prévient dès qu'un indicateur sort de l'ordinaire ou qu'une alerte santé arrive | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Falerte_sante.yaml) |
| 🔋 **Batterie du collier faible** | Prévient au passage à « Faible » ou « Critique », puis le soir si le collier n'est toujours pas en charge | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Fbatterie_faible.yaml) |
| 📅 **Abonnement bientôt expiré** | Prévient X jours avant la fin de l'abonnement, la veille, et s'il expire | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Ffin_abonnement.yaml) |
| 🏠 **Alerte maison quand l'animal sort** | Sortie de clôture : notification avec bouton « Voir sur la carte », lumières qui clignotent ([Light Sync Plus](https://github.com/Dujonkev/light-sync-plus)) et message sur le [sac LED](https://github.com/Dujonkev/loy-backpack), chaque partie facultative | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Falerte_maison_sortie.yaml) |
| 📡 **Collier hors ligne ou détaché** | Prévient si le traceur ne répond plus ou si le clip du collier est détaché (avec délai de confirmation) | [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Fcollier_hors_ligne.yaml) |

Après l'import : **Paramètres → Automatisations et scènes → Blueprints**, puis crée l'automatisation. Fichiers : [`blueprints/automation/tractive_plus/`](blueprints/automation/tractive_plus/).

## 🛠️ Action `tractive_plus.probe`

Réservée aux administrateurs : interroge un endpoint de l'API Tractive et renvoie la réponse JSON, pratique pour explorer de nouvelles données.

```yaml
action: tractive_plus.probe
data:
  path: pet/<pet_id>/health/overview
  aps: false
```

La réponse n'est renvoyée que dans la variable de réponse de l'action, jamais dans les journaux. Une réponse binaire (photo…) arrive encodée en base64 (`result_base64`, `size`). Les chemins qui sortiraient de l'API Tractive sont refusés.

## 🩺 Dépannage

<details>
<summary>L'intégration ne se charge pas</summary>

Vérifie tes identifiants Tractive : une réauthentification est proposée dans **Paramètres → Appareils et services**.
</details>

<details>
<summary>Des capteurs sont indisponibles</summary>

Tous les champs ne sont pas renvoyés par tous les modèles de traceur ni tous les abonnements.
</details>

<details>
<summary>Activer les journaux détaillés</summary>

```yaml
logger:
  default: warning
  logs:
    custom_components.tractive_plus: debug
```
</details>

<details>
<summary>Signaler un problème</summary>

**Paramètres → Appareils et services → Tractive Plus → ⋮ → Télécharger les diagnostics** (e-mail, mot de passe, positions GPS et noms masqués), puis ouvre une [issue](https://github.com/Dujonkev/tractive-plus/issues) avec ce fichier.
</details>

## 🤝 Contribuer

Issues et pull requests bienvenues. Les libellés des entités vivent dans [`custom_components/tractive_plus/translations/`](custom_components/tractive_plus/translations/) : ajouter une langue revient à déposer un fichier `<code_langue>.json` sur le modèle de `fr.json`.

```bash
pip install -r requirements_test.txt
pytest          # tests
ruff check .    # linter, aussi lancé par la CI
```

Publier une version : mettre à jour `version` dans `manifest.json`, puis pousser un tag `vX.Y.Z` (la release GitHub est créée automatiquement).

## 📄 Versions, avertissement et licence

Nouveautés de chaque version : [CHANGELOG.md](CHANGELOG.md).

Projet personnel, non affilié à Tractive GmbH ni à Home Assistant. « Tractive » est une marque de son propriétaire; ce dépôt utilise l'API non documentée du service, qui peut évoluer sans préavis. Distribué sous licence [MIT](LICENSE).

## 🇬🇧 English

**Tractive Plus** complements (or optionally replaces, via standalone mode) the official Tractive integration for Home Assistant. It signs in to your Tractive account with its own session and exposes 41 sensors (plus optional battery %), 5 binary sensors, 3 control switches (Live Tracking, LED, Buzzer), pet profile photo (`image`), virtual fence `event` and presence entities, an optional GPS `device_tracker`, configurable polling options, and a `probe` action to explore the API. Entities are translated into English and French.

Install it from the Home Assistant Marketplace (**Settings → Marketplace**, search for *Tractive Plus*), restart Home Assistant, then add **Tractive Plus** from **Settings → Devices & services** and enter your Tractive email and password. Credentials can later be changed with **⋮ → Reconfigure**. Requires Home Assistant 2025.2 or newer.
