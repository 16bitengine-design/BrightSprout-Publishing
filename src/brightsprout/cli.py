"""Command-line entry point for BrightSprout Publishing."""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
SPEC_PATH = ROOT / "BOOK_SPECIFICATION.yaml"


def validate_spec() -> int:
    if not SPEC_PATH.exists():
        print(f"Missing specification: {SPEC_PATH}")
        return 1
    with SPEC_PATH.open("r", encoding="utf-8") as handle:
        spec = yaml.safe_load(handle)
    defaults = spec.get("defaults", {})
    trim = defaults.get("trim_size", {})
    checks = {
        "A5 width": trim.get("width_mm") == 148,
        "A5 height": trim.get("height_mm") == 210,
        "36 interior pages": defaults.get("interior_pages") == 36,
        "solution edition required": defaults.get("pairing", {}).get("required") is True,
        "matching page numbering": defaults.get("pairing", {}).get("identical_page_numbering") is True,
    }
    failed = [name for name, passed in checks.items() if not passed]
    for name, passed in checks.items():
        print(f"[{'PASS' if passed else 'FAIL'}] {name}")
    if failed:
        print("Specification validation failed: " + ", ".join(failed))
        return 1
    print("BrightSprout production specification is valid.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="brightsprout")
    parser.add_argument("command", choices=["validate-spec"])
    args = parser.parse_args()
    if args.command == "validate-spec":
        raise SystemExit(validate_spec())


if __name__ == "__main__":
    main()
