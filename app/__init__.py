from .version import __version__, APP_NAME, GITHUB_REPO

__all__ = ["__version__", "APP_NAME", "GITHUB_REPO", "main"]


def main():
    from .main_window import main as _main
    return _main()
