"""Command-line interface. Commands and flags are the same as in stasis 0.1.x."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .config import StasisError, load_config


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stasis",
        description="A simple static site generator with deployment to S3/Cloudfront.",
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("init", help="create a starter site in the current (empty) directory")
    sub.add_parser("clean", help="empty the publish directory and delete caches")

    p = sub.add_parser("build", help="build the site into the publish directory")
    p.add_argument("--target", default="dev", choices=["dev", "prod"])
    p.add_argument("--drafts", action="store_true", help="include posts from the drafts folder")

    sub.add_parser("serve", help="serve the publish directory on localhost")

    p = sub.add_parser("deploy", help="sync the publish directory to S3")
    p.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    return parser


def run(argv: list[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    try:
        if args.command == "init":
            from .init import init

            init(args, None)
            return 0

        conf = load_config()
        if args.command == "clean":
            from .clean import clean as func
        elif args.command == "build":
            from .build import build as func
        elif args.command == "serve":
            from .serve import serve as func
        else:
            from .deploy import deploy as func
        func(args, conf)
    except StasisError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


def main() -> None:
    sys.exit(run())
