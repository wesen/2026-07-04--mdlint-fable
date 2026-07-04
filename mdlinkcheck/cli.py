"""Command-line entry point: argument parsing, discovery, orchestration."""

import argparse
import fnmatch
import sys
from pathlib import Path

from mdlinkcheck.checker import check
from mdlinkcheck.model import Report
from mdlinkcheck.parser import parse_file
from mdlinkcheck.report import to_human, to_json


def discover(root: Path, ignores: list[str]) -> list[Path]:
    files = sorted(p for p in root.rglob("*.md") if p.is_file())
    kept = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        if not any(fnmatch.fnmatch(rel, g) for g in ignores):
            kept.append(p)
    return kept


def run_scan(root: Path, ignores: list[str]) -> Report:
    parsed = [
        parse_file(p, rel=p.relative_to(root).as_posix())
        for p in discover(root, ignores)
    ]
    return check(parsed)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mdlinkcheck",
        description="Validate internal links in a directory of Markdown files.",
    )
    ap.add_argument("directory", help="root to scan recursively for *.md files")
    ap.add_argument(
        "--json", action="store_true", help="emit the JSON report to stdout"
    )
    ap.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="GLOB",
        help="fnmatch glob (relative to <directory>, forward slashes) of files "
        "to exclude from scanning; may be repeated",
    )
    args = ap.parse_args(argv)  # unknown flag / missing arg -> argparse exits 2

    root = Path(args.directory)
    if not root.is_dir():
        print(f"mdlinkcheck: error: not a directory: {root}", file=sys.stderr)
        return 2

    report = run_scan(root, args.ignore)
    print(to_json(report) if args.json else to_human(report))
    return 1 if report.broken else 0
