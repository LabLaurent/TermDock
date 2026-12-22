# Changelog

Format basé sur [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et versionnage
[SemVer](https://semver.org/lang/fr/) (`MAJEUR.MINEUR.CORRECTIF`).

## [0.1.0] - 2026-12-22
### Ajouté
- Client SSH desktop (PySide6 + Paramiko) avec terminal interactif ANSI/couleurs.
- Navigateur SFTP intégré (liste, navigation, upload/download, renommage, suppression, nouveau dossier).
- Vue partagée terminal + SFTP dans la même fenêtre, sessions en onglets.
- Synchronisation du panneau SFTP sur les commandes `cd` saisies dans le terminal (SSH → SFTP).
- Affichage discret de la version dans la barre d’état.
