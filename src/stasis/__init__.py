"""Stasis: a simple static site generator with deployment to S3/Cloudfront."""

__version__ = "0.2.0"


def main() -> None:
    """Console entry point (kept here so ``stasis:main`` from 0.1.x still resolves)."""
    from .cli import main as _main

    _main()
