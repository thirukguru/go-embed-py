"""CLI for staticembed.

Usage::

    # From directives in source file
    staticembed generate --source app.py --root assets/

    # From CLI arguments
    staticembed generate -f SCHEMA=sql/schema.sql TEMPLATES="templates/*.html"

    # Inspect without generating
    staticembed inspect --source app.py --root assets/
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from staticembed._core import (
    embed_files,
    embed_from_source,
    parse_directives,
    resolve_files,
)


def main(argv: list[str] | None = None) -> int:
    """Entry point for the ``staticembed`` CLI."""
    parser = argparse.ArgumentParser(
        prog="staticembed",
        description="Go-style file embedding for Python",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {_get_version()}",
    )
    sub = parser.add_subparsers(dest="command")

    # --- generate ---
    gen = sub.add_parser("generate", help="Generate embedded Python module")
    gen.add_argument(
        "--source", "-s",
        help="Source file containing # staticembed: directives",
    )
    gen.add_argument("--root", "-r", default=".", help="Root directory for file resolution")
    gen.add_argument("--output", "-o", default="_embedded.py", help="Output module path")
    gen.add_argument("--compress", "-z", action="store_true", help="Compress with zlib")
    gen.add_argument("--string", action="store_true", help="Decode as UTF-8 strings")
    gen.add_argument(
        "--files", "-f",
        nargs="+",
        metavar="VAR=GLOB",
        help="Embed files: VAR_NAME=path/glob (e.g. SCHEMA=sql/*.sql)",
    )

    # --- inspect ---
    insp = sub.add_parser("inspect", help="Show what would be embedded (dry run)")
    insp.add_argument("--source", "-s", help="Source file with directives")
    insp.add_argument("--root", "-r", default=".", help="Root directory")
    insp.add_argument("--files", "-f", nargs="+", metavar="VAR=GLOB")

    args = parser.parse_args(argv)

    if args.command == "generate":
        return _cmd_generate(args, parser)
    elif args.command == "inspect":
        return _cmd_inspect(args, parser)
    else:
        parser.print_help()
        return 0


def _cmd_generate(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.source:
        out = embed_from_source(args.source, args.root, args.output, args.compress)
        print(f"Generated {out} from directives in {args.source}")
        return 0

    if args.files:
        file_map = _parse_file_args(args.files, parser)
        out = embed_files(file_map, args.root, args.output, args.compress, args.string)
        print(f"Generated {out} with {len(file_map)} embed(s)")
        return 0

    parser.error("Provide --source or --files")
    return 1  # unreachable


def _cmd_inspect(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    root = Path(args.root).resolve()
    total_files = 0
    total_bytes = 0

    if args.source:
        directives = parse_directives(Path(args.source))
        if not directives:
            print(f"No staticembed directives found in {args.source}")
            return 1
        print(f"Directives in {args.source}:\n")
        for d in directives:
            files = resolve_files(root, d.pattern)
            flags = []
            if d.as_string:
                flags.append("string")
            if d.compress:
                flags.append("compress")
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            print(f"  {d.var_name} <- {d.pattern}{flag_str}  ({len(files)} file(s))")
            for rel, data in files:
                print(f"    {rel}  ({len(data):,} bytes)")
                total_files += 1
                total_bytes += len(data)

    elif args.files:
        file_map = _parse_file_args(args.files, parser)
        for var, glob in file_map.items():
            files = resolve_files(root, glob)
            print(f"  {var} <- {glob}  ({len(files)} file(s))")
            for rel, data in files:
                print(f"    {rel}  ({len(data):,} bytes)")
                total_files += 1
                total_bytes += len(data)
    else:
        parser.error("Provide --source or --files")
        return 1

    print(f"\nTotal: {total_files} file(s), {total_bytes:,} bytes")
    return 0


def _parse_file_args(
    items: list[str], parser: argparse.ArgumentParser
) -> dict[str, str]:
    file_map: dict[str, str] = {}
    for item in items:
        var, sep, glob = item.partition("=")
        if not sep or not glob:
            parser.error(f"Invalid format: {item!r} (expected VAR=GLOB)")
        file_map[var.strip()] = glob.strip()
    return file_map


def _get_version() -> str:
    try:
        from staticembed import __version__

        return __version__
    except ImportError:
        return "unknown"


if __name__ == "__main__":
    sys.exit(main())
