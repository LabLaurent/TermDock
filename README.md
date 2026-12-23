# TermDock

Client desktop SSH + SFTP (PySide6) réunissant :

- un **terminal SSH interactif** avec coloration ANSI/256 couleurs (pyte),
- un **navigateur SFTP** intégré (listing, navigation, upload/download, renommage, suppression,
  nouveau dossier),
- les deux dans **la même fenêtre**, côte à côte (panneau partageable via le splitter),
- plusieurs sessions sous forme d’**onglets**,
- synchronisation automatique du panneau SFTP quand vous tapez `cd` dans le terminal (SSH → SFTP).
- **thème clair / sombre** et **affichage au démarrage** (fenêtre / maximisée / plein écran) réglables depuis **⚙ Paramètres** (mémorisés entre les lancements ; un redémarrage est proposé après changement). Bascule plein écran à tout moment avec **F11** ou le bouton « ⛶ Plein écran ».
- menu clic droit SFTP : télécharger, envoyer, **nouveau fichier**, nouveau dossier, renommer, supprimer.
- **copier/coller dans le terminal** : sélection à la souris puis `Ctrl+C` (ou `Ctrl+Maj+C`), coller avec `Ctrl+V` (ou clic molette / menu clic droit) ; `Ctrl+C` sans sélection envoie l'interruption au serveur.
- **complétion TAB** : `Tab` complète les commandes et noms de fichiers via le shell distant (bash/zsh) ; un mode « Locale (depuis SFTP) » est disponible dans **⚙ Paramètres** pour les shells minimaux. `Maj+Tab` change de focus.

## Installation (depuis les sources)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## Lancement

```powershell
.\.venv\Scripts\python main.py
```

## Versionnage

Le projet suit le [Semantic Versioning](https://semver.org/lang/fr/) (`MAJEUR.MINEUR.CORRECTIF`),
convention détaillée sur Wikipedia : https://fr.wikipedia.org/wiki/Version_d%27un_logiciel

- Version courante : définie dans `app/version.py` (`__version__`).
- Historique : `CHANGELOG.md`.
- Tag git : `vX.Y.Z` (ex. `v1.0.0`).

### Publier une nouvelle version
1. Mettre à jour `app/version.py` (`__version__`).
2. Ajouter la section correspondante dans `CHANGELOG.md`.
3. Commit puis tag :
   ```powershell
   git add -A
   git commit -m "chore(release): vX.Y.Z"
   git tag -a vX.Y.Z -m "vX.Y.Z"
   git push origin main --tags
   ```

## Exécutable portable (.exe) et mise à jour

### Build portable local (Windows)
```powershell
.\build_portable.ps1
```
Produit un ZIP portable : `dist/TermDock-portable-win64-vX.Y.Z.zip` contenant
`TermDock.exe` (mode `--onedir` PyInstaller, sans installation).

### Release automatique (GitHub Actions)
Le workflow `.github/workflows/release-portable.yml` build le portable Windows et l’attache
à la **GitHub Release** quand un tag `v*` est poussé (ou via exécution manuelle).

### Mise à jour
- L’appli affiche sa version en bas à droite et propose **Aide → Vérifier les mises à jour**.
- La vérification consulte la dernière release GitHub (`LabLaurent/TermDock`) et propose
  d’ouvrir la page de téléchargement si une version plus récente existe.
- Mise à jour portable : télécharger le nouveau ZIP, puis remplacer le dossier de l’app.

## Couleurs dans le terminal SSH

La coloration dépend de ce que le **serveur distant** émet (séquences ANSI). Si vous ne voyez pas
de couleurs, activez-les côté serveur/utilisateur :

- Vérifier le support couleur : `echo $TERM` (idéalement `xterm-256color`).
- Forcer les couleurs pour `ls` (bash) : ajouter dans `~/.bashrc` :
  ```bash
  export TERM=xterm-256color
  alias ls='ls --color=auto'
  alias grep='grep --color=auto'
  ```
  puis `source ~/.bashrc`.
- Git en couleur : `git config --global color.ui auto`
- Invite colorée (exemple bash) dans `~/.bashrc` :
  ```bash
  PS1='\[\e[1;32m\]\u@\h\[\e[0m\]:\[\e[1;34m\]\w\[\e[0m\]\$ '
  ```
- Pour des couleurs plus riches (syntaxe, etc.), installez des outils côté serveur comme
  `lsd`/`eza` (remplacement de `ls`) ou `bat` (remplacement de `cat`).

Le client envoie déjà `TERM=xterm-256color` lors de la connexion (réglable dans la boîte de
connexion).

## Licence

Distribué sous licence MIT. Voir [LICENSE](LICENSE).
