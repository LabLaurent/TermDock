from .version import __version__, APP_NAME

__all__ = ["__version__", "APP_NAME", "main"]


def main():
    from .main_window import main as _main
    return _main()
