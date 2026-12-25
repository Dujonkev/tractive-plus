# Journal des versions

## 0.8.2

- **Correction** : tant que le collier n'a pas envoyé ses données de santé, les capteurs et la carte affichent « Pas encore synchronisé » au lieu de `not_synced_yet`.

## 0.8.1

- **Home Assistant 2027** : le traceur GPS ne dépend plus d'une propriété que Home Assistant retire en 2027.7. L'attribut `battery_level` reste disponible.
- Les erreurs de délai dépassé ont maintenant un message lisible dans les journaux.
- **Reconfigurer** : l'intégration ne se recharge plus deux fois de suite après la modification.

## 0.8.0

- **Carte Lovelace dédiée `custom:tractive-plus-card`**, chargée automatiquement : photo, distance de la maison, activité heure par heure, sommeil, santé, et boutons suivi en direct, lumière et son.
- **Nouveau capteur « Distance de la maison »** : distance en mètres, avec la direction (nord, sud-est…) en attribut.

## 0.7.0

- **Nouvelles entités** : traceur GPS, photo de l'animal, événement de clôture, interrupteurs suivi en direct, mode économie de batterie, LED et buzzer.
- **Nouveaux capteurs** : batterie, temps d'activité et objectif quotidien, sommeil de jour et de nuit, perturbations du sommeil, jours restants d'abonnement.
- **Options** de l'intégration.
- Une clôture renommée dans Tractive affiche bien son nouveau nom ; une clôture supprimée est retirée (pas en cas de panne passagère).
- Diagnostics : Wi-Fi, adresses MAC, IMEI, facturation et géométrie des zones masqués.
- Cartes d'exemple : activité 24 h, santé de la semaine et tableau de bord complet (Ultra Card).

## 0.6.1

- **API plus robuste** : un jeton refusé n'est redemandé qu'une fois, les réponses
  « trop de requêtes » sont réessayées avec une attente croissante, et une réponse
  d'authentification ou de données invalide donne une erreur claire.
- Blueprints **« Résumé santé du soir »** et **« Alerte santé »**.
- Logo de l'intégration rafraîchi.
- Documentation : installation via le **Marketplace** de Home Assistant (au lieu de HACS).

## 0.6.0

- **États traduits** : 16 capteurs (santé, batterie, source de position, abonnement, zone,
  clip…) s'affichent en français au lieu des valeurs brutes de l'API.
- ⚠️ La valeur réelle de ces états passe en minuscules (`NORMAL` → `normal`,
  `KNOWN_WIFI` → `known_wifi`) : mettez à jour une automatisation qui les comparerait.
- Icônes selon l'état (batterie faible, abonnement expiré, rythme cardiaque élevé…).
- Carte de tableau de bord prête à l'emploi et blueprint « Alerte sortie de clôture virtuelle ».

## 0.5.1

- Messages d'erreur traduits (français / anglais).
- Service `probe` : une réponse binaire (photo…) est renvoyée en base64 au lieu d'échouer.

## 0.5.0

- Reconfiguration des identifiants, tests de l'API, Ruff et releases automatiques.

## 0.4.0

- Appels à l'API Tractive en parallèle (4 au maximum à la fois).
- Un nouvel animal apparaît sans recharger l'intégration ; un tracker retiré passe
  « indisponible ».
- Diagnostics téléchargeables, données personnelles masquées.
- Clôtures virtuelles : classe « présence » et nom traduisible.
- Sécurité : le service `probe` refuse les chemins hors de l'API Tractive.

## 0.3.0

- Connexion propre à Tractive (e-mail + mot de passe) : plus de dépendance à
  l'intégration Tractive officielle. Réauthentification gérée par Home Assistant.
- **Mise à jour depuis une version < 0.3.0** : Home Assistant demande de réauthentifier ;
  entités et historique sont conservés.

## 0.2.3

- Une nouvelle clôture virtuelle obtient son capteur sans recharger l'intégration.

## 0.2.2

- Robustesse : erreurs explicites quand la session Tractive est indisponible, animaux
  incomplets ignorés, dates plus sûres.

## 0.2.1

- Images de marque (icône et logo) affichées dans Home Assistant 2026.3+.

## 0.2.0

- Noms d'entités traduits (français et anglais).

## 0.1.0

- Première version publique : 35 capteurs et 4 capteurs binaires supplémentaires,
  service `tractive_plus.probe`.
