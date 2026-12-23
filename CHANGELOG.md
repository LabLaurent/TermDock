# Changelog

Format basé sur [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et versionnage
[SemVer](https://semver.org/lang/fr/) (`MAJEUR.MINEUR.CORRECTIF`).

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
