<p align="center">
  <img src="custom_components/tractive_plus/brand/logo.png" alt="Tractive Plus" width="340">
</p>

<h1 align="center">Tractive Plus — intégration Home Assistant</h1>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-custom-41BDF5.svg" alt="HACS custom"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green.svg" alt="MIT"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.2%2B-blue.svg" alt="Home Assistant 2025.2+">
  <a href="https://github.com/Dujonkev/tractive-plus/actions/workflows/validate.yaml"><img src="https://github.com/Dujonkev/tractive-plus/actions/workflows/validate.yaml/badge.svg" alt="Validate"></a>
</p>


<p align="center"><img src="docs/apercu.png" alt="Aperçu" width="900"></p>

## Pourquoi cette intégration ?

L'intégration officielle **Tractive** de Home Assistant n'expose qu'une petite partie
des données renvoyées par l'API : position, batterie et quelques compteurs d'activité.

**Tractive Plus** vient la compléter : elle se connecte à votre compte Tractive avec
sa propre session (indépendante de l'intégration officielle) et publie une
trentaine d'entités additionnelles pour chaque tracker et chaque animal,
traduites en français et en anglais. Les deux intégrations peuvent fonctionner
côte à côte.

## Fonctionnalités

**Tracker (35 capteurs)** : altitude, précision de la position, source de position
(GPS / LTE / Wi-Fi), horodatage de la dernière position, vitesse, cap, état de la
batterie, raison de l'état courant, statut matériel, dernier rapport matériel, état
du clip, état de température, version du firmware, édition matérielle, mode économie
de batterie, sensibilité des clôtures virtuelles.

**Zones et abonnement** : zone d'économie d'énergie active, type de zone prioritaire,
date d'entrée et dernière détection dans la zone, statut / fin / formule / périodicité
de l'abonnement.

**Santé et activité de l'animal** : fréquence cardiaque au repos, fréquence
respiratoire au repos, aboiements, grattage, alertes santé, progression de l'objectif
d'activité, sommeil total, activité de l'heure en cours, dernière synchronisation,
objectifs quotidiens de distance et de points.

**Capteurs binaires (4)** : présence dans une zone d'économie d'énergie, assurance
active, abonnement reconductible, phase de séparation.

**Clôtures virtuelles** : un capteur de présence par clôture (« Zone Jardin »…),
ajouté automatiquement quand vous en créez une nouvelle dans l'appli Tractive.

**Diagnostics** : *Paramètres → Appareils et services → Tractive Plus → ⋮ →
Télécharger les diagnostics* produit un fichier à joindre aux tickets ; l'e-mail,
le mot de passe, les positions GPS et les noms y sont masqués.

**Service `tractive_plus.probe`** (réservé aux administrateurs) : interroge un
endpoint de l'API Tractive et renvoie la réponse JSON, pratique pour explorer de
nouvelles données.

## Nouveautés 0.6.0

- **États traduits** : les capteurs qui affichaient les valeurs brutes de l'API
  (« NORMAL », « OCCASIONAL », « KNOWN_WIFI », « REGULAR », « POWER_SAVING »…) sont
  désormais des capteurs à liste de valeurs, affichés en français : « Normal »,
  « Occasionnelles », « Wi-Fi connu », « Normale », « Économie d'énergie »…
  Une valeur encore inconnue de l'intégration reste affichée telle quelle.
- ⚠️ **Changement à vérifier** : la valeur réelle de ces états passe en minuscules
  (`NORMAL` → `normal`, `KNOWN_WIFI` → `known_wifi`). Si une automatisation, un script
  ou une carte compare l'un de ces états, mets la valeur à jour.

## Nouveautés 0.5.1

- Messages d'erreur traduits (français / anglais) : service `probe`, échec de mise à
  jour, identifiants refusés.
- Service `probe` : une réponse binaire (photo…) est désormais renvoyée encodée en
  base64 (`result_base64`, `size`) au lieu de faire échouer l'appel.

## Nouveautés 0.5.0

- **Reconfigurer** : changez l'e-mail ou le mot de passe Tractive sans supprimer
  l'intégration (Paramètres → Appareils et services → Tractive Plus → ⋮ → Reconfigurer).
- Tests complets du client API (jeton, erreurs 401/429, coupures réseau).
- Linter ruff et Dependabot dans la CI, releases GitHub automatiques.

## Nouveautés 0.4.0

- Rafraîchissement plus rapide : les appels à l'API Tractive partent en parallèle
  (4 au maximum à la fois) au lieu d'un par un.
- Un nouvel animal ajouté au compte apparaît sans recharger l'intégration ; les
  entités d'un tracker retiré passent « indisponible » et son appareil peut être
  supprimé depuis Home Assistant.
- Diagnostics téléchargeables avec données personnelles masquées.
- Clôtures virtuelles : classe « présence » (Présent / Absent) et nom traduisible.
- Sécurité : le service `probe` refuse les chemins qui sortiraient de l'API
  Tractive (le jeton de connexion ne peut plus partir vers un autre site).
- Corrections : « Sommeil total » vaut « inconnu » au lieu de 0 sans données ;
  le cap s'affiche en « ° » ; l'abonnement rattaché au tracker est préféré.
- Tests automatiques (pytest) exécutés par la CI GitHub.

## Prérequis

- Home Assistant 2025.2 ou plus récent (2026.3+ pour l'affichage du logo)
- Un compte Tractive (e-mail et mot de passe)
- Un tracker Tractive avec un abonnement actif

## Installation

### Via HACS (dépôt personnalisé)

1. HACS → menu ⋮ → **Dépôts personnalisés**
2. URL : `https://github.com/Dujonkev/tractive-plus`, catégorie : **Integration**
3. Rechercher **Tractive Plus**, installer, puis redémarrer Home Assistant
4. **Paramètres → Appareils et services → Ajouter une intégration → Tractive Plus**

### Manuellement

Copier le dossier `custom_components/tractive_plus` dans le dossier
`custom_components` de votre configuration, redémarrer Home Assistant, puis ajouter
l'intégration.

## Configuration

Le flux de configuration demande l'e-mail et le mot de passe de votre compte
Tractive. Si le mot de passe change, Home Assistant vous propose de le ressaisir
(réauthentification). Pour changer d'e-mail ou de mot de passe sans supprimer
l'intégration : **Paramètres → Appareils et services → Tractive Plus → ⋮ →
Reconfigurer** (le compte Tractive doit rester le même). Chaque tracker apparaît comme un appareil **Tractive Plus**
portant le nom de l'animal. Les données sont rafraîchies toutes les 2 minutes (les
endpoints lents, santé et abonnement, sont interrogés moins souvent).

> **Mise à jour depuis une version < 0.3.0** : après la mise à jour, Home Assistant
> signale que Tractive Plus doit être réauthentifié. Saisissez vos identifiants
> Tractive : vos entités et leur historique sont conservés.

## Exemple : service probe

```yaml
action: tractive_plus.probe
data:
  path: pet/<pet_id>/health/overview
  aps: false
```

La réponse JSON est renvoyée uniquement dans la variable de réponse de l'action ;
elle n'est jamais écrite dans les journaux. L'action est réservée aux
administrateurs.

## 🎨 Carte prête à l'emploi

Uniquement des cartes natives de Home Assistant : rien à installer. Tableau de bord →
✏️ **Modifier** → **+ Ajouter une carte** → **Manuel**, puis colle le YAML ci-dessous
(aussi dans [`examples/carte-dashboard.yaml`](examples/carte-dashboard.yaml)).

<details>
<summary>Afficher le YAML de la carte</summary>

```yaml
# Carte « Tractive Plus » prête à l'emploi (cartes natives de Home Assistant uniquement).
# Remplace « mon_chien » par le nom de ton animal et « tracker_xxxxxxxx » par celui
# de ton tracker (tels qu'ils apparaissent dans les entités).
type: vertical-stack
cards:
  - type: heading
    heading: Mon chien
    icon: mdi:dog-side
    badges:
      - type: entity
        entity: sensor.animaux_tracker_xxxxxxxx_etat_de_la_batterie
        show_state: true
      - type: entity
        entity: binary_sensor.animaux_tracker_xxxxxxxx_dans_la_zone_d_economie_d_energie
        show_state: true
  - type: gauge
    entity: sensor.animaux_mon_chien_progression_de_l_objectif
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
      - entity: sensor.animaux_mon_chien_sommeil_total
        name: Sommeil
      - entity: sensor.animaux_mon_chien_frequence_cardiaque_au_repos
        name: Cœur
      - entity: sensor.animaux_mon_chien_frequence_respiratoire_au_repos
        name: Respiration
      - entity: sensor.animaux_mon_chien_aboiements
        name: Aboiements
      - entity: sensor.animaux_mon_chien_demangeaisons
        name: Grattage
      - entity: sensor.animaux_mon_chien_alertes_sante_non_lues
        name: Alertes
  - type: entities
    title: Tracker
    entities:
      - entity: sensor.animaux_tracker_xxxxxxxx_zone_d_economie_d_energie
        name: Zone
      - entity: sensor.animaux_tracker_xxxxxxxx_derniere_position
        name: Dernière position
        format: relative
      - entity: sensor.animaux_tracker_xxxxxxxx_source_de_position
        name: Source
      - entity: sensor.animaux_tracker_xxxxxxxx_fin_d_abonnement
        name: Fin d'abonnement
        format: date
```

</details>

## 🤖 Blueprint : Alerte sortie de clôture virtuelle

[![Importer le blueprint dans Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Fsortie_cloture.yaml)

Notification quand l'animal quitte une clôture Tractive (avec un délai anti-fausse alerte), et au retour si tu veux. Clique sur le bouton, puis **Paramètres → Automatisations
et scènes → Blueprints → Alerte sortie de clôture virtuelle** pour créer l'automatisation.
Fichier : [`blueprints/automation/tractive_plus/sortie_cloture.yaml`](blueprints/automation/tractive_plus/sortie_cloture.yaml).

## 🩺 Blueprints santé

- **Résumé santé du soir** [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Fresume_sante.yaml) :
  chaque soir, objectif d'activité, sommeil, rythmes au repos, aboiements et grattage en une notification.
- **Alerte santé** [![Importer](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDujonkev%2Ftractive-plus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftractive_plus%2Falerte_sante.yaml) :
  prévient dès qu'un indicateur sort de l'ordinaire ou qu'une alerte santé arrive.

## Exemple de dashboard (Lovelace)

Une carte complete pour visualiser un animal (activite, bien-etre, tracker, historique) peut etre construite avec la carte tierce custom:ultra-card (a installer separement via HACS, voir https://github.com/WJDDesigns/Ultra-Card). Remplacez les identifiants d'entites par les votres avant de l'utiliser.

![Exemple de dashboard Tractive Plus](dashboard-example.png)


```yaml
type: custom:ultra-card
_config_version: 2
card_background: linear-gradient(135deg, rgba(255,152,0,0.16), rgba(76,175,80,0.12))
card_border_radius: 18
card_border_color: var(--divider-color)
card_border_width: 1
card_padding: 20
layout:
  rows:
    - id: dj-hero
      columns:
        - id: dj-hero-c
          modules:
            - id: text-1789067496777-0c2op23vd
              type: text
              text: 🐶 VOTRE_ANIMAL
              font_size: 30
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-f19g1aedr
              type: text
              text: Suivi Tractive
              font_size: 15
              font_weight: '500'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {{ "🏠 À la maison" if
                is_state("device_tracker.tracker_VOTRE_TRACKER_ID","home") else "🐾 En
                vadrouille" }}  ·  🔋 {{
                states("sensor.tracker_VOTRE_TRACKER_ID_batterie") }} %  ·  🎯 {{
                states("sensor.animaux_VOTRE_ANIMAL_progression_de_l_objectif") }} %
    - id: dj-sep1
      columns:
        - id: dj-sep1c
          modules:
            - id: separator-1789067496777-mqvt1t1p6
              type: separator
              separator_style: line
              thickness: 1
              margin: normal
              width_percent: 100
              color: rgba(255,255,255,0.15)
    - id: dj-goal
      columns:
        - id: dj-goalc
          modules:
            - id: text-1789067496777-6rh22pujw
              type: text
              text: 🎯 Objectif d’activité du jour
              font_size: 16
              font_weight: '700'
              color: var(--primary-text-color)
              alignment: left
              intro_animation: fadeIn
            - id: bar-1789067496777-cu49agty4
              type: bar
              entity: sensor.animaux_VOTRE_ANIMAL_progression_de_l_objectif
              percentage_type: entity
              percentage_entity: sensor.animaux_VOTRE_ANIMAL_progression_de_l_objectif
              percentage_min: 0
              percentage_max: 100
              height: 24
              bar_style: flat
              bar_size: medium
              bar_radius: round
              bar_direction: left-to-right
              bar_width: 100
              show_percentage: true
              show_value: false
              label_alignment: space-between
              use_gradient: true
              gradient_display_mode: full
              gradient_stops:
                - id: '1'
                  position: 0
                  color: '#ff5252'
                - id: '2'
                  position: 50
                  color: '#ffc107'
                - id: '3'
                  position: 100
                  color: '#4caf50'
              bar_color: var(--success-color)
              background_color: rgba(255,255,255,0.08)
              intro_animation: fadeIn
              tap_action:
                action: nothing
              hold_action:
                action: nothing
              double_tap_action:
                action: nothing
            - id: text-1789067496777-099uzm8z8
              type: text
              text: Activité du jour
              font_size: 13
              font_weight: '400'
              color: var(--secondary-text-color)
              alignment: right
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {{ states("sensor.VOTRE_ANIMAL_temps_d_activite") }} min réalisées sur
                {{ states("sensor.VOTRE_ANIMAL_objectif_quotidien") }} min · {{
                states("sensor.animaux_VOTRE_ANIMAL_objectif_de_points_quotidien") }}
                pts visés
    - id: dj-stats1
      columns:
        - id: col-act
          modules:
            - id: text-1789067496777-nik12xnei
              type: text
              text: 🏃 Activité
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-s47w3gz57
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {% set v = states("sensor.VOTRE_ANIMAL_temps_d_activite")|int(0) %}{{
                v // 60 }}h{{ "%02d"|format(v % 60) }}
        - id: col-rep
          modules:
            - id: text-1789067496777-u2p29a1ox
              type: text
              text: 🛋️ Repos
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-h17ckp4cm
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {% set v = states("sensor.VOTRE_ANIMAL_temps_de_repos")|int(0) %}{{ v
                // 60 }}h{{ "%02d"|format(v % 60) }}
        - id: col-slp
          modules:
            - id: text-1789067496777-dyj9hocyk
              type: text
              text: 😴 Sommeil total
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-81z5wl80t
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {% set v = states("sensor.animaux_VOTRE_ANIMAL_sommeil_total")|int(0)
                %}{{ v // 60 }}h{{ "%02d"|format(v % 60) }}
        - id: col-now
          modules:
            - id: text-1789067496777-fb8w5kw5u
              type: text
              text: ⏱️ Cette heure
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-dybd9gj4q
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {{ states("sensor.animaux_VOTRE_ANIMAL_activite_de_l_heure_en_cours")
                }} min
      column_layout: 25-25-25-25
      gap: 14
      content_alignment: center
      responsive_column_layouts:
        laptop:
          layout: 25-25-25-25
        tablet:
          layout: 50-50
        mobile:
          layout: 50-50
    - id: dj-stats2
      columns:
        - id: col-sd
          modules:
            - id: text-1789067496777-vacoho8al
              type: text
              text: ☀️ Sieste
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-o6o3p79bp
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {% set v = states("sensor.VOTRE_ANIMAL_sommeil_de_jour")|int(0) %}{{ v
                // 60 }}h{{ "%02d"|format(v % 60) }}
        - id: col-sn
          modules:
            - id: text-1789067496777-n2cjf8zyp
              type: text
              text: 🌙 Nuit
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-wsfj9fp6k
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {% set v = states("sensor.VOTRE_ANIMAL_sommeil_de_nuit")|int(0) %}{{ v
                // 60 }}h{{ "%02d"|format(v % 60) }}
        - id: col-al
          modules:
            - id: text-1789067496777-x8jq2qun0
              type: text
              text: 🔔 Alertes santé
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-yeabj3d76
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {% set v =
                states("sensor.animaux_VOTRE_ANIMAL_alertes_sante_non_lues")|int(0)
                %}{{ v }} non lue{{ "s" if v > 1 else "" }}
      column_layout: 33-33-33
      gap: 14
      content_alignment: center
      responsive_column_layouts:
        laptop:
          layout: 33-33-33
        tablet:
          layout: 33-33-33
        mobile:
          layout: 1-col
    - id: dj-sep2
      columns:
        - id: dj-sep2c
          modules:
            - id: separator-1789067496777-p646b20ik
              type: separator
              separator_style: line
              thickness: 1
              margin: normal
              width_percent: 100
              color: rgba(255,255,255,0.15)
            - id: text-1789067496777-76wu0roj6
              type: text
              text: ❤️ Bien-être
              font_size: 16
              font_weight: '700'
              color: var(--primary-text-color)
              alignment: left
              intro_animation: fadeIn
    - id: dj-health
      columns:
        - id: col-hc
          modules:
            - id: text-1789067496777-b45xrqv52
              type: text
              text: ❤️ Cœur
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-f8g148ui4
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {{ "Normal" if
                states("sensor.animaux_VOTRE_ANIMAL_frequence_cardiaque_au_repos") ==
                "normal" else
                states("sensor.animaux_VOTRE_ANIMAL_frequence_cardiaque_au_repos")|title
                }}
        - id: col-hr
          modules:
            - id: text-1789067496777-sq39nzeaw
              type: text
              text: 🫁 Respiration
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-ip5rtkh4z
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {{ "Normale" if
                states("sensor.animaux_VOTRE_ANIMAL_frequence_respiratoire_au_repos")
                == "normal" else
                states("sensor.animaux_VOTRE_ANIMAL_frequence_respiratoire_au_repos")|title
                }}
        - id: col-hb
          modules:
            - id: text-1789067496777-94010iy3g
              type: text
              text: 🗣️ Aboiements
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-0jbur0dlu
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {{ "Normaux" if states("sensor.animaux_VOTRE_ANIMAL_aboiements") ==
                "normal" else states("sensor.animaux_VOTRE_ANIMAL_aboiements")|title
                }}
        - id: col-hi
          modules:
            - id: text-1789067496777-xdh5y95xl
              type: text
              text: 🐾 Démangeaisons
              font_size: 13
              font_weight: '600'
              color: var(--secondary-text-color)
              alignment: center
              intro_animation: fadeIn
            - id: text-1789067496777-nf78vgu0k
              type: text
              text: —
              font_size: 21
              font_weight: '800'
              color: var(--primary-text-color)
              alignment: center
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {% set v = states("sensor.animaux_VOTRE_ANIMAL_demangeaisons") %}{{
                "Rares" if v == "infrequent" else ("Normales" if v == "normal"
                else v|title) }}
      column_layout: 25-25-25-25
      gap: 14
      content_alignment: center
      responsive_column_layouts:
        laptop:
          layout: 25-25-25-25
        tablet:
          layout: 50-50
        mobile:
          layout: 50-50
    - id: dj-sep3
      columns:
        - id: dj-sep3c
          modules:
            - id: separator-1789067496777-4o9ylyl7l
              type: separator
              separator_style: line
              thickness: 1
              margin: normal
              width_percent: 100
              color: rgba(255,255,255,0.15)
            - id: text-1789067496777-0r2izscoq
              type: text
              text: 📍 Tracker
              font_size: 16
              font_weight: '700'
              color: var(--primary-text-color)
              alignment: left
              intro_animation: fadeIn
    - id: dj-track
      columns:
        - id: dj-trackc1
          modules:
            - id: bar-1789067496777-2esfvnluy
              type: bar
              entity: sensor.tracker_VOTRE_TRACKER_ID_batterie
              percentage_type: entity
              percentage_entity: sensor.tracker_VOTRE_TRACKER_ID_batterie
              percentage_min: 0
              percentage_max: 100
              height: 22
              bar_style: flat
              bar_size: medium
              bar_radius: round
              bar_direction: left-to-right
              bar_width: 100
              show_percentage: true
              show_value: false
              label_alignment: space-between
              use_gradient: true
              gradient_display_mode: full
              gradient_stops:
                - id: '1'
                  position: 0
                  color: '#ff5252'
                - id: '2'
                  position: 40
                  color: '#ffc107'
                - id: '3'
                  position: 100
                  color: '#4caf50'
              bar_color: var(--success-color)
              background_color: rgba(255,255,255,0.08)
              intro_animation: fadeIn
              tap_action:
                action: nothing
              hold_action:
                action: nothing
              double_tap_action:
                action: nothing
            - id: text-1789067496777-26oseb3ty
              type: text
              text: Tracker
              font_size: 13
              font_weight: '400'
              color: var(--secondary-text-color)
              alignment: left
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                {{ "⚡ en charge" if
                is_state("binary_sensor.tracker_VOTRE_TRACKER_ID_en_charge","on") else
                ("✅ opérationnel" if
                is_state("sensor.tracker_VOTRE_TRACKER_ID_statut","operational") else
                states("sensor.tracker_VOTRE_TRACKER_ID_statut")) }} · 🎯 précision {{
                states("sensor.animaux_tracker_VOTRE_TRACKER_ID_precision_de_la_position")
                }} m · 🌙 éco. énergie {{ "activée" if
                is_state("binary_sensor.tracker_VOTRE_TRACKER_ID_power_saving","on")
                else "désactivée" }}
        - id: dj-trackc2
          modules:
            - id: text-1789067496777-1edf1n8u6
              type: text
              text: Position
              font_size: 13
              font_weight: '400'
              color: var(--secondary-text-color)
              alignment: left
              intro_animation: fadeIn
              unified_template_mode: true
              unified_template: >-
                📍 {{ "À la maison" if
                is_state("device_tracker.tracker_VOTRE_TRACKER_ID","home") else
                states("device_tracker.tracker_VOTRE_TRACKER_ID")|capitalize }} · 🛰️ {%
                set s =
                states("sensor.animaux_tracker_VOTRE_TRACKER_ID_source_de_position")
                %}{{ "Wi-Fi connu" if s == "known_wifi" else ("GPS" if s ==
                "gps" else s) }}

                ⏱️ {% set d = (as_timestamp(now()) -
                as_timestamp(states("sensor.animaux_tracker_VOTRE_TRACKER_ID_derniere_position"),
                0))|int %}{% if d < 60 %}vu il y a {{ d }} s{% elif d < 3600
                %}vu il y a {{ d // 60 }} min{% else %}vu il y a {{ d // 3600 }}
                h {{ (d % 3600) // 60 }} min{% endif %}

                💳 Abonnement {{
                states("sensor.animaux_tracker_VOTRE_TRACKER_ID_formule_d_abonnement")|capitalize
                }} jusqu’au {{
                as_timestamp(states("sensor.animaux_tracker_VOTRE_TRACKER_ID_fin_d_abonnement"),
                0)|timestamp_custom("%d/%m/%Y") }}
      column_layout: 50-50
      gap: 14
      content_alignment: center
      responsive_column_layouts:
        laptop:
          layout: 50-50
        tablet:
          layout: 50-50
        mobile:
          layout: 1-col
    - id: dj-graph-title
      columns:
        - id: dj-graph-title-c
          modules:
            - id: separator-1789067496777-v2mfmt0gp
              type: separator
              separator_style: line
              thickness: 1
              margin: normal
              width_percent: 100
              color: rgba(255,255,255,0.15)
            - id: text-1789067496777-qrzbgpfsh
              type: text
              text: 📈 Historique d’activité
              font_size: 16
              font_weight: '700'
              color: var(--primary-text-color)
              alignment: left
              intro_animation: fadeIn
    - id: dj-graph
      columns:
        - id: dj-graph-c
          modules:
            - id: external_card-1789067496777-br1dnex3t
              type: external_card
              name: Activité de VOTRE_ANIMAL (7 jours)
              card_type: custom:mini-graph-card
              card_config:
                type: custom:mini-graph-card
                name: Activité de VOTRE_ANIMAL (7 jours)
                entities:
                  - entity: sensor.VOTRE_ANIMAL_temps_d_activite
                    name: Activité
                    color: '#ff9800'
                  - entity: sensor.VOTRE_ANIMAL_temps_de_repos
                    name: Repos
                    color: '#2196f3'
                hours_to_show: 168
                show:
                  graph: bar
                  legend: true
                  fill: fade
                card_mod:
                  style: |
                    {% set tint = 'rgba(90,90,100,0.10)' %}
                    ha-card {
                      position: relative;
                      border-radius: 22px;
                      overflow: hidden;
                      background:
                        radial-gradient(circle at 30% 20%, rgba(255,255,255,0.22), rgba(255,255,255,0) 45%),
                        radial-gradient(circle at 75% 85%, rgba(0,0,0,0.35), rgba(0,0,0,0) 60%),
                            linear-gradient({{ tint }}, {{ tint }}),
                            var(--card-background-color);
                      box-shadow:
                        0 14px 28px rgba(0,0,0,0.55),
                        0 4px 10px rgba(0,0,0,0.4),
                        inset 0 2px 2px rgba(255,255,255,0.28),
                        inset 0 -12px 20px rgba(0,0,0,0.5),
                        inset 0 0 0 1px rgba(255,255,255,0.06);
                      border: 1px solid rgba(255,255,255,0.12);
                      transform: perspective(800px) rotateX(2deg);
                      transition: transform 0.35s ease, box-shadow 0.35s ease;
                      animation: gaugeBreathe3d 5s ease-in-out infinite;
                    }
                    ha-card::before {
                      content: "";
                      position: absolute;
                      top: 0; left: 0; right: 0;
                      height: 45%;
                      background: linear-gradient(to bottom, rgba(255,255,255,0.16), rgba(255,255,255,0) 100%);
                      pointer-events: none;
                      border-radius: 22px 22px 50% 50% / 22px 22px 30px 30px;
                    }
                    ha-card:hover {
                      transform: perspective(800px) rotateX(0deg) translateY(-4px) scale(1.02);
                    }
                    @keyframes gaugeBreathe3d {
                      0%, 100% { box-shadow: 0 14px 28px rgba(0,0,0,0.55), 0 4px 10px rgba(0,0,0,0.4), inset 0 2px 2px rgba(255,255,255,0.28), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 0 rgba(255,255,255,0); }
                      50% { box-shadow: 0 18px 34px rgba(0,0,0,0.6), 0 6px 14px rgba(0,0,0,0.45), inset 0 2px 2px rgba(255,255,255,0.34), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 26px rgba(255,255,255,0.14); }
                    }
    - id: dj-cmd-title
      columns:
        - id: dj-cmd-title-c
          modules:
            - id: separator-1789067496777-i33n7odh2
              type: separator
              separator_style: line
              thickness: 1
              margin: normal
              width_percent: 100
              color: rgba(255,255,255,0.15)
            - id: text-1789067496777-qtgyuf1vb
              type: text
              text: 🎛️ Commandes du tracker
              font_size: 16
              font_weight: '700'
              color: var(--primary-text-color)
              alignment: left
              intro_animation: fadeIn
    - id: dj-cmd
      column_layout: 33-33-33
      gap: 14
      content_alignment: center
      responsive_column_layouts:
        laptop:
          layout: 33-33-33
        tablet:
          layout: 33-33-33
        mobile:
          layout: 1-col
      columns:
        - id: dj-cmd-c0
          modules:
            - id: external_card-1789067496777-ubhkj53f4
              type: external_card
              name: 🔊 Buzzer
              card_type: custom:mushroom-entity-card
              card_config:
                type: custom:mushroom-entity-card
                entity: switch.tracker_VOTRE_TRACKER_ID_buzzer
                name: 🔊 Buzzer
                icon: mdi:volume-high
                layout: vertical
                fill_container: true
                card_mod:
                  style: >
                    {% set tint = 'rgba(255,193,7,0.30)' if
                    is_state('switch.tracker_VOTRE_TRACKER_ID_buzzer','on') else
                    'rgba(90,90,100,0.10)' %}

                    ha-card {
                      position: relative;
                      border-radius: 22px;
                      overflow: hidden;
                      background:
                        radial-gradient(circle at 30% 20%, rgba(255,255,255,0.22), rgba(255,255,255,0) 45%),
                        radial-gradient(circle at 75% 85%, rgba(0,0,0,0.35), rgba(0,0,0,0) 60%),
                            linear-gradient({{ tint }}, {{ tint }}),
                            var(--card-background-color);
                      box-shadow:
                        0 14px 28px rgba(0,0,0,0.55),
                        0 4px 10px rgba(0,0,0,0.4),
                        inset 0 2px 2px rgba(255,255,255,0.28),
                        inset 0 -12px 20px rgba(0,0,0,0.5),
                        inset 0 0 0 1px rgba(255,255,255,0.06);
                      border: 1px solid rgba(255,255,255,0.12);
                      transform: perspective(800px) rotateX(2deg);
                      transition: transform 0.35s ease, box-shadow 0.35s ease;
                      animation: gaugeBreathe3d 5s ease-in-out infinite;
                    }

                    ha-card::before {
                      content: "";
                      position: absolute;
                      top: 0; left: 0; right: 0;
                      height: 45%;
                      background: linear-gradient(to bottom, rgba(255,255,255,0.16), rgba(255,255,255,0) 100%);
                      pointer-events: none;
                      border-radius: 22px 22px 50% 50% / 22px 22px 30px 30px;
                    }

                    ha-card:hover {
                      transform: perspective(800px) rotateX(0deg) translateY(-4px) scale(1.02);
                    }

                    @keyframes gaugeBreathe3d {
                      0%, 100% { box-shadow: 0 14px 28px rgba(0,0,0,0.55), 0 4px 10px rgba(0,0,0,0.4), inset 0 2px 2px rgba(255,255,255,0.28), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 0 rgba(255,255,255,0); }
                      50% { box-shadow: 0 18px 34px rgba(0,0,0,0.6), 0 6px 14px rgba(0,0,0,0.45), inset 0 2px 2px rgba(255,255,255,0.34), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 26px rgba(255,255,255,0.14); }
                    }
                icon_color: white
        - id: dj-cmd-c1
          modules:
            - id: external_card-1789067496777-19p3vegvg
              type: external_card
              name: 💡 LED
              card_type: custom:mushroom-entity-card
              card_config:
                type: custom:mushroom-entity-card
                entity: switch.tracker_VOTRE_TRACKER_ID_led
                name: 💡 LED
                icon: mdi:led-on
                layout: vertical
                fill_container: true
                card_mod:
                  style: >
                    {% set tint = 'rgba(255,193,7,0.30)' if
                    is_state('switch.tracker_VOTRE_TRACKER_ID_led','on') else
                    'rgba(90,90,100,0.10)' %}

                    ha-card {
                      position: relative;
                      border-radius: 22px;
                      overflow: hidden;
                      background:
                        radial-gradient(circle at 30% 20%, rgba(255,255,255,0.22), rgba(255,255,255,0) 45%),
                        radial-gradient(circle at 75% 85%, rgba(0,0,0,0.35), rgba(0,0,0,0) 60%),
                            linear-gradient({{ tint }}, {{ tint }}),
                            var(--card-background-color);
                      box-shadow:
                        0 14px 28px rgba(0,0,0,0.55),
                        0 4px 10px rgba(0,0,0,0.4),
                        inset 0 2px 2px rgba(255,255,255,0.28),
                        inset 0 -12px 20px rgba(0,0,0,0.5),
                        inset 0 0 0 1px rgba(255,255,255,0.06);
                      border: 1px solid rgba(255,255,255,0.12);
                      transform: perspective(800px) rotateX(2deg);
                      transition: transform 0.35s ease, box-shadow 0.35s ease;
                      animation: gaugeBreathe3d 5s ease-in-out infinite;
                    }

                    ha-card::before {
                      content: "";
                      position: absolute;
                      top: 0; left: 0; right: 0;
                      height: 45%;
                      background: linear-gradient(to bottom, rgba(255,255,255,0.16), rgba(255,255,255,0) 100%);
                      pointer-events: none;
                      border-radius: 22px 22px 50% 50% / 22px 22px 30px 30px;
                    }

                    ha-card:hover {
                      transform: perspective(800px) rotateX(0deg) translateY(-4px) scale(1.02);
                    }

                    @keyframes gaugeBreathe3d {
                      0%, 100% { box-shadow: 0 14px 28px rgba(0,0,0,0.55), 0 4px 10px rgba(0,0,0,0.4), inset 0 2px 2px rgba(255,255,255,0.28), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 0 rgba(255,255,255,0); }
                      50% { box-shadow: 0 18px 34px rgba(0,0,0,0.6), 0 6px 14px rgba(0,0,0,0.45), inset 0 2px 2px rgba(255,255,255,0.34), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 26px rgba(255,255,255,0.14); }
                    }
                icon_color: white
        - id: dj-cmd-c2
          modules:
            - id: external_card-1789067496777-vu5v6bepo
              type: external_card
              name: 📍 Suivi en direct
              card_type: custom:mushroom-entity-card
              card_config:
                type: custom:mushroom-entity-card
                entity: switch.tracker_VOTRE_TRACKER_ID_suivi_en_direct
                name: 📍 Suivi en direct
                icon: mdi:crosshairs-gps
                layout: vertical
                fill_container: true
                card_mod:
                  style: >
                    {% set tint = 'rgba(255,193,7,0.30)' if
                    is_state('switch.tracker_VOTRE_TRACKER_ID_suivi_en_direct','on')
                    else 'rgba(90,90,100,0.10)' %}

                    ha-card {
                      position: relative;
                      border-radius: 22px;
                      overflow: hidden;
                      background:
                        radial-gradient(circle at 30% 20%, rgba(255,255,255,0.22), rgba(255,255,255,0) 45%),
                        radial-gradient(circle at 75% 85%, rgba(0,0,0,0.35), rgba(0,0,0,0) 60%),
                            linear-gradient({{ tint }}, {{ tint }}),
                            var(--card-background-color);
                      box-shadow:
                        0 14px 28px rgba(0,0,0,0.55),
                        0 4px 10px rgba(0,0,0,0.4),
                        inset 0 2px 2px rgba(255,255,255,0.28),
                        inset 0 -12px 20px rgba(0,0,0,0.5),
                        inset 0 0 0 1px rgba(255,255,255,0.06);
                      border: 1px solid rgba(255,255,255,0.12);
                      transform: perspective(800px) rotateX(2deg);
                      transition: transform 0.35s ease, box-shadow 0.35s ease;
                      animation: gaugeBreathe3d 5s ease-in-out infinite;
                    }

                    ha-card::before {
                      content: "";
                      position: absolute;
                      top: 0; left: 0; right: 0;
                      height: 45%;
                      background: linear-gradient(to bottom, rgba(255,255,255,0.16), rgba(255,255,255,0) 100%);
                      pointer-events: none;
                      border-radius: 22px 22px 50% 50% / 22px 22px 30px 30px;
                    }

                    ha-card:hover {
                      transform: perspective(800px) rotateX(0deg) translateY(-4px) scale(1.02);
                    }

                    @keyframes gaugeBreathe3d {
                      0%, 100% { box-shadow: 0 14px 28px rgba(0,0,0,0.55), 0 4px 10px rgba(0,0,0,0.4), inset 0 2px 2px rgba(255,255,255,0.28), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 0 rgba(255,255,255,0); }
                      50% { box-shadow: 0 18px 34px rgba(0,0,0,0.6), 0 6px 14px rgba(0,0,0,0.45), inset 0 2px 2px rgba(255,255,255,0.34), inset 0 -12px 20px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.06), 0 0 26px rgba(255,255,255,0.14); }
                    }
                icon_color: white
      display_mode: every
      display_conditions:
        - id: cond_1786838073282_4deod
          type: entity_state
          ui_expanded: true
          entity: switch.tracker_VOTRE_TRACKER_ID_led
          operator: '='
          value: disponible
          attribute: ''
    - id: dj-map
      columns:
        - id: dj-mapc
          modules:
            - id: external_card-1789067496777-qgobcte0l
              type: external_card
              name: Carte
              card_type: map
              card_config:
                type: map
                entities:
                  - person.VOTRE_ANIMAL
                hours_to_show: 12
                aspect_ratio: '16:9'
                theme_mode: auto
    - id: dj-btn
      columns:
        - id: dj-btnc1
          modules:
            - id: button-1789067496777-u14onjifi
              type: button
              label: Carte complète
              style: glass
              show_icon: true
              icon: mdi:map-search
              icon_position: before
              tap_action:
                action: navigate
                navigation_path: /map
              hold_action:
                action: nothing
              double_tap_action:
                action: nothing
        - id: dj-btnc2
          modules:
            - id: button-1789067496777-483wqlf6r
              type: button
              label: Détails tracker
              style: glass
              show_icon: true
              icon: mdi:dog
              icon_position: before
              tap_action:
                action: more-info
                entity: device_tracker.tracker_VOTRE_TRACKER_ID
              hold_action:
                action: nothing
              double_tap_action:
                action: nothing
      column_layout: 50-50
      gap: 14
      content_alignment: center
      responsive_column_layouts:
        laptop:
          layout: 50-50
        tablet:
          layout: 50-50
        mobile:
          layout: 50-50
card_mod:
  style: |
    ha-card {
      position: relative;
      border-radius: 22px;
      overflow: hidden;
      background:
        radial-gradient(circle at 25% 15%, rgba(255,255,255,0.20), rgba(255,255,255,0) 45%),
        radial-gradient(circle at 80% 90%, rgba(0,0,0,0.35), rgba(0,0,0,0) 60%),
        linear-gradient(135deg, rgba(255,152,0,0.14), rgba(76,175,80,0.12)),
        var(--card-background-color);
      box-shadow:
        0 14px 28px rgba(0,0,0,0.45),
        0 4px 10px rgba(0,0,0,0.35),
        inset 0 2px 2px rgba(255,255,255,0.25),
        inset 0 -12px 20px rgba(0,0,0,0.35),
        inset 0 0 0 1px rgba(255,255,255,0.06);
      border: 1px solid rgba(255,255,255,0.12);
    }
```

## Dépannage

- **L'intégration ne se charge pas** : vérifiez vos identifiants Tractive (une
  réauthentification est proposée dans **Paramètres → Appareils et services**).
- **Des capteurs sont indisponibles** : tous les champs ne sont pas renvoyés par tous
  les modèles de tracker ni tous les abonnements.
- **Journaux détaillés** :

```yaml
logger:
  default: warning
  logs:
    custom_components.tractive_plus: debug
```

## Contribuer

Les issues et les pull requests sont bienvenues. Les entités reposent sur des
`translation_key` et leurs libellés vivent dans
`custom_components/tractive_plus/translations/` : ajouter une langue revient à
déposer un fichier `<code_langue>.json` sur le modèle de `fr.json`.

```bash
pip install -r requirements_test.txt
pytest          # tests
ruff check .    # linter, aussi lancé par la CI
```

Pour publier une version : mettre à jour `version` dans `manifest.json`, puis
pousser un tag `vX.Y.Z`. La release GitHub (avec ses notes) est créée
automatiquement.

## Avertissement

Projet personnel, non affilié à Tractive GmbH ni à Home Assistant. « Tractive » est
une marque de son propriétaire respectif ; ce dépôt utilise l'API non documentée du
service, qui peut évoluer sans préavis.

Sous licence MIT.

## English

**Tractive Plus** complements the official Tractive integration for Home Assistant.
It signs in to your Tractive account with its own session (both integrations can run
side by side) and adds around thirty extra entities per tracker and pet: tracker
telemetry, hardware status, power-saving zones, subscription, health and activity
data, plus a `probe` service to explore the API. All entities are translated into
English and French.

Install it through HACS (custom repository `https://github.com/Dujonkev/tractive-plus`,
category *Integration*), restart Home Assistant, then add **Tractive Plus** from
**Settings → Devices & services** and enter your Tractive email and password.
Credentials can later be changed with **⋮ → Reconfigure**. Requires Home Assistant
2025.2 or newer.
