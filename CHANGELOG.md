# Changelog

Format basé sur [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et versionnage
[SemVer](https://semver.org/lang/fr/) (`MAJEUR.MINEUR.CORRECTIF`).

## [1.1.10] - 2026-12-28
### Corrigé
- Synchro `cd` → SFTP plus fiable : reconnaissance du nouveau dossier directement dans le **prompt affiché** après la commande (même si la ligne saisie n'a pas été reconnue), prise en charge des prompts sans espace après `#`/`$`/`>` et du dernier prompt reçu sans retour à la ligne, et affichage dans le **Journal** des erreurs SFTP qui empêchaient la navigation (auparavant silencieuses, par exemple permissions sur `/var/lib/3cxpbx`).

## [1.1.9] - 2026-12-28
### Modifié
- Panneau SFTP à l'ouverture : le séparateur donne désormais ~42 % de la largeur au navigateur (au moins 420 px, contre ~222 px auparavant), avec une largeur minimale de 360 px ; la colonne « Nom » récupère l'espace (≈228 px à 1280 px de large au lieu de 16 px) grâce à la désactivation de l'étirement de la dernière colonne et à des largeurs fixées pour Taille / Type / Modifié.
- Bandeau du haut supprimé : le libellé d'état (« Prêt », « Connecté à… ») n'était plus utile (les messages restent dans le **Journal** en bas et la barre d'état), laissant une barre vide ; la **roue crantée « Paramètres »** est désormais placée sur la ligne des onglets, à droite.

### Corrigé
- Onglet « Accueil » : le cadre du message de bienvenue était limité à sa hauteur minimale, ce qui tronquait les deux lignes du texte ; le cadre prend désormais sa hauteur naturelle et le texte s'affiche entièrement.

## [1.1.8] - 2026-12-28
### Modifié
- Le bouton « ✕ » de l'onglet actif est **rouge en permanence** (`#ff6b6b` sombre / `#cf222e` clair), et pas seulement au survol ; le survol garde le fond rouge avec le « ✕ » blanc.
- Bandeau du haut simplifié : suppression de la poignée à points (barre non déplaçable), plus de texte « Paramètres » ni de bouton « Vérifier les mises à jour » ; une **roue crantée** (icône seule, infobulle) est alignée à droite, l'état de connexion reste à gauche.
- « Vérifier les mises à jour » est désormais accessible depuis **⚙ → Vérifier les mises à jour**, à côté de « Clés d'hôte connues… ».
- « Nouvelle connexion » devient un onglet « ＋ » placé **à la suite des onglets** (accessible aussi par `Ctrl+N`) ; au lancement, un **onglet « Accueil »** s'ouvre par défaut avec un bouton de connexion, au lieu de la fenêtre de connexion. La vérification des mises à jour au démarrage reste active en arrière-plan.

## [1.1.7] - 2026-12-28
### Modifié
- Onglets un peu plus gais et lisibles dans les deux thèmes : onglet actif en bleu (`#356a9b` sombre / `#2e8ecf` clair) avec texte blanc, survol coloré, coins plus arrondis et fine ligne d'accent bleue au-dessus du panneau ; onglets inactifs légèrement nuancés pour mieux distinguer les sessions.

## [1.1.6] - 2026-12-24
### Modifié
- Le script d'installation renomme automatiquement le dossier portable pour qu'il corresponde à la version installée (`TermDock-portable-win64-v1.1.2` → `TermDock-portable-win64-v1.1.6`) lorsque le nom suit la convention `-vX.Y.Z` ; repli sur une mise à jour sur place si le renommage échoue ou si le dossier cible existe déjà.

## [1.1.5] - 2026-12-24
### Corrigé
- « Installer et redémarrer » fermait l'application sans la relancer : sur Windows, `DETACHED_PROCESS` empêchait le script PowerShell d'installation (`-WindowStyle Hidden -File`) de s'exécuter. `app/launcher.py` utilise désormais `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP` (exécution cachée fiable, processus enfant survivant à la sortie de TermDock).
- La fenêtre de confirmation d'installation peut être créée derrière la fenêtre de connexion : elle est maintenant `ApplicationModal`, rattachée à la fenêtre modale active, remontée au premier plan avec un bouton explicite « Installer et redémarrer » ; une course entre « Annuler » et la fin du téléchargement ne peut plus ouvrir la connexion avant la décision d'installation.

## [1.1.4] - 2026-12-24
### Corrigé
- Le bouton « Vérifier les mises à jour » du bandeau ne déclenchait pas le téléchargement après le clic sur « Télécharger et installer » : la réponse de la boîte de dialogue était ignorée sur ce chemin (seul le démarrage automatique la traitait). Le téléchargement + installation démarrent maintenant depuis les deux chemins, et la fenêtre de progression est explicitement affichée au premier plan.

## [1.1.3] - 2026-12-24
### Corrigé
- Synchronisation SSH → SFTP sur `cd` : la détection s'appuie désormais sur la **ligne de commande réellement affichée par le shell distant** (analyse de l'écho, codes ANSI retirés) en plus de la saisie locale. Les commandes longues ou complexes comme `cd /var/lib/3cxpbx/`, la complétion TAB côté serveur, le collage (y compris avec collage délimité) et les redessins de ligne par readline sont maintenant suivis correctement. Un seul timer de navigation évite les courses entre détections successives.

### Modifié
- Bandeau du haut : **icône + texte** pour « Nouvelle connexion », « Paramètres » et « Vérifier les mises à jour » (les boutons SFTP restent en icônes avec infobulles).

## [1.1.2] - 2026-12-24
### Modifié
- Au démarrage, la vérification de mise à jour (exécutée dans un thread, sans bloquer l'interface) et la proposition de mise à jour ont lieu **avant** la fenêtre de connexion SSH ; la fenêtre de connexion s'ouvre ensuite (après téléchargement/refus ou échec réseau).

### Corrigé
- Blocage « TermDock ne répond pas » lors du clic sur « Télécharger et installer » : les signaux du thread de téléchargement étaient connectés à des lambdas et s'exécutaient dans le thread de fond, accédant illégalement à la boîte de progression. Toutes les connexions vers l'interface sont désormais explicitement `Qt.QueuedConnection`.

## [1.1.1] - 2026-12-24
### Ajouté
- Bouton « Nouveau fichier… » dans la barre d'actions du panneau SFTP (en plus du menu clic droit).
- Tri par nom (A → Z) par défaut dans la liste SFTP ; cliquer sur un en-tête de colonne pour changer le tri.

### Modifié
- Boutons en **icônes** (avec infobulles) dans la barre du haut et le panneau SFTP, dessinés dans le thème clair/sombre courant ; icône « œil » pour le mot de passe.
- Le compteur « N élément(s) » n'apparaît plus dans la barre du haut : celle-ci affiche uniquement l'état de connexion ; les messages SFTP vont dans la barre d'état et le journal.

## [1.1.0] - 2026-12-24
### Ajouté
- **Vérification des clés d'hôte SSH** (`~/.ssh/known_hosts`) : les clés inconnues ou modifiées sont affichées avec leur empreinte SHA256 et requièrent une confirmation explicite avant connexion ; `AutoAddPolicy` est remplacé par `RejectPolicy`.
- Gestion des clés d'hôte connues depuis **⚙ Paramètres → Clés d'hôte connues…** (consultation des empreintes, suppression d'une entrée).
- **Mise à jour automatique** de l'exécutable portable : vérification silencieuse au démarrage (réglable dans ⚙ Paramètres), téléchargement du ZIP de la dernière release GitHub avec barre de progression, puis installation et relance après confirmation.

### Modifié
- Barre d'outils allégée : suppression des boutons « Fermer l'onglet » et « ⛶ Plein écran » (les onglets se ferment toujours via leur bouton « ✕ »).
- Suppression du mode « Plein écran » des réglages de démarrage et du raccourci F11 afin de conserver les boutons Windows de réduction/fermeture.

### Corrigé
- Redémarrage depuis ⚙ Paramètres : lancement détaché fiable (`subprocess.Popen` / `DETACHED_PROCESS`) pour que TermDock se relance bien après « Redémarrer maintenant ? ».

## [1.0.0] - 2026-12-23
### Ajouté
- **Complétion TAB** dans le terminal SSH : `Tab` est désormais transmis au shell distant (complétion native bash/zsh des commandes et fichiers) au lieu d'être intercepté par Qt pour le changement de focus (`Maj+Tab` continue de changer de focus).
- Réglage « Complétion TAB » dans **⚙ Paramètres** : `Serveur (bash/zsh)` (par défaut) ou `Locale (depuis SFTP)` pour compléter noms de fichiers/dossiers et commandes courantes même sur un shell minimal.

### Note
- Première version stable : périmètre complet (SSH + SFTP intégrés, onglets, synchronisation `cd`, thèmes, copier/coller, complétion, portable Windows). À partir de 1.0, la compatibilité des réglages et des fonctionnalités existantes est préservée.

## [0.1.6] - 2026-12-23
### Ajouté
- Copier/coller dans le terminal SSH : sélection à la souris (clic-glissé), `Ctrl+C` / `Ctrl+Maj+C` / `Ctrl+Insert` pour copier, `Ctrl+V` / `Ctrl+Maj+V` / `Maj+Insert` / clic molette pour coller, menu clic droit Copier/Coller, et prise en charge du « bracketed paste ».

### Corrigé
- Bouton de fermeture des onglets : bouton « ✕ » explicite et fiable à droite de chaque onglet (fermeture de n'importe quel onglet, libération des ressources).

## [0.1.5] - 2026-12-23
### Ajouté
- Icône de l'application (`assets/termdock.ico`) intégrée à l'exe portable et à la fenêtre/barre des tâches.
- Action « Nouveau fichier… » dans le menu clic droit du panneau SFTP.
- Réglage « Affichage au démarrage » (Fenêtre / Maximisée / Plein écran) dans **⚙ Paramètres**, plus bouton « ⛶ Plein écran » (F11) pour basculer à tout moment.
- Proposition de redémarrage (Oui / Non) après changement du thème ou de l'affichage au démarrage.

### Corrigé
- Application immédiate du thème : erreur lors du changement à chaud (`self.application()` → `QApplication.instance()`).

## [0.1.4] - 2026-12-23
### Ajouté
- Bouton « ⚙ Paramètres » avec choix du thème clair / sombre (interface + terminal, sauvegardé entre les lancements).

### Corrigé
- Libellés français du panneau SFTP (dont « Télécharger ») : réparation des caractères accentués corrompus.

## [0.1.3] - 2026-12-23
### Ajouté
- Bouton « œil » pour afficher/masquer le mot de passe dans la fenêtre de connexion.
- Icônes par type (dossier/fichier/extension) dans le panneau SFTP.

### Modifié
- Police légèrement agrandie (UI et terminal).
- Vérification des mises à jour : message explicite si la release est inaccessible (dépôt privé / 404) avec bouton pour ouvrir les releases.

## [0.1.2] - 2026-12-23
### Modifié
- Renommage du projet en **TermDock** (nom de l'app, fenêtre, binaire/ZIP portable, dépôt GitHub).

## [0.1.1] - 2026-12-22
### Ajouté
- Packaging portable Windows (.exe via PyInstaller) + script `build_portable.ps1`.
- Workflow GitHub Actions pour publier le ZIP portable sur les releases taguées `v*`.
- Menu "Aide → Vérifier les mises à jour" (vérifie la dernière release GitHub).

## [0.1.0] - 2026-12-22
### Ajouté
- Client SSH desktop (PySide6 + Paramiko) avec terminal interactif ANSI/couleurs.
- Navigateur SFTP intégré (liste, navigation, upload/download, renommage, suppression, nouveau dossier).
- Vue partagée terminal + SFTP dans la même fenêtre, sessions en onglets.
- Synchronisation du panneau SFTP sur les commandes `cd` saisies dans le terminal (SSH → SFTP).
- Affichage discret de la version dans la barre d’état.
