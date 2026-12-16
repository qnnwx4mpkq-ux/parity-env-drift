"""Command-line interface for Parity."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from .core import (
    Change,
    check_required,
    compare,
    load_env,
    parse_required,
    render_example,
    render_json,
    render_text,
)

__version__ = "0.2.0"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="parity",
        description="Detect configuration drift between two dotenv files.",
    )
    parser.add_argument("--version", action="version", version=f"parity {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    diff = sub.add_parser("diff", help="compare two .env files")
    diff.add_argument("baseline", type=Path, help="the reference/baseline .env")
    diff.add_argument("candidate", type=Path, help="the .env to compare against")
    diff.add_argument("-f", "--format", choices=["text", "json"], default="text")
    diff.add_argument(
        "--required", type=Path, default=None,
        help="optional file listing required keys (one per line)",
    )
    diff.add_argument(
        "--fail-on-drift", action="store_true",
        help="exit 1 if any error-severity drift is found (for CI)",
    )

    init = sub.add_parser("init", help="generate a safe .env.example from a .env file")
    init.add_argument("source", type=Path, help="the .env file to use as a template")
    init.add_argument(
        "-o", "--output", type=Path, default=Path(".env.example"),
        help="output path (default: .env.example)",
    )
    init.add_argument(
        "--force", action="store_true",
        help="overwrite the output file if it already exists",
    )
    return parser


def _render(changes: List[Change], fmt: str, base: dict, cand: dict) -> str:
    if fmt == "json":
        return render_json(changes, base, cand)
    return render_text(changes, base, cand)


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "diff":
        for path in (args.baseline, args.candidate):
            if not path.exists():
                print(f"error: file not found: {path}", file=sys.stderr)
                return 2
        base = load_env(args.baseline)
        cand = load_env(args.candidate)
        changes = compare(base, cand)
        if args.required:
            if not args.required.exists():
                print(f"error: required file not found: {args.required}", file=sys.stderr)
                return 2
            changes += check_required(cand, parse_required(args.required.read_text(encoding="utf-8")))
        print(_render(changes, args.format, base, cand))
        if args.fail_on_drift and any(c.severity == "error" for c in changes):
            return 1
        return 0
    if args.command == "init":
        if not args.source.exists():
            print(f"error: source file not found: {args.source}", file=sys.stderr)
            return 2
        if args.output.exists() and not args.force:
            print(f"error: {args.output} exists; use --force to overwrite", file=sys.stderr)
            return 2
        template = render_example(load_env(args.source))
        args.output.write_text(template, encoding="utf-8")
        print(f"wrote {args.output} ({template.count(chr(10))} lines, secrets blanked)")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
