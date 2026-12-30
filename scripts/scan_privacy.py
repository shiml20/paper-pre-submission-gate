#!/usr/bin/env python3
"""Scan a directory, repository, .tar.gz, or .zip archive for PII, credentials, and local paths.

Usage:
  python3 scripts/scan_privacy.py /path/to/repo_or_archive
  python3 scripts/scan_privacy.py /path/to/release.tar.gz --max-show 30
"""
from __future__ import annotations

import argparse
import re
import tarfile
import zipfile
from pathlib import Path
from typing import Iterator

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".mypy_cache", ".pytest_cache"}
TEXT_EXTS = {
    ".py", ".json", ".jsonl", ".csv", ".tsv", ".md", ".txt", ".yaml", ".yml",
    ".tex", ".bib", ".bbl", ".sh", ".toml", ".cfg", ".ini", ".html", ".js", ".ts",
}

PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "us_phone": re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)"),
    "cn_phone": re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d[- ]?\d{4}[- ]?\d{4}(?!\d)"),
    "api_token": re.compile(
        r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
        r"sk-[A-Za-z0-9_-]{20,}|olp_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|"
        r"AKIA[0-9A-Z]{16})\b"
    ),
    "password_like": re.compile(
        r"(?i)(?:password|passwd|pwd)\s*[:=]\s*['\"]?[^\s'\",;}{]{6,}"
    ),
    "at_password_literal": re.compile(
        r"\b[A-Za-z][A-Za-z0-9]{3,}@[0-9]{2,}[A-Za-z0-9!#$%^&*]*\b"
    ),
    "local_path": re.compile(
        r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|/mnt/[A-Za-z0-9._-]+/|/root/|C:\\\\Users\\\\)"
    ),
}

ALLOWLIST_SUBSTRS = (
    "<REDACTED_",
    "example.com",
    "example@email.com",
    "your_email@",
    "/path/to/",
    "/your_path/",
)


def iter_sources(target: Path) -> Iterator[tuple[str, str]]:
    if target.is_dir():
        for p in sorted(target.rglob("*")):
            if any(part in SKIP_DIRS for part in p.parts):
                continue
            if not p.is_file():
                continue
            if p.suffix.lower() not in TEXT_EXTS and p.name not in {"Dockerfile", "Makefile", "LICENSE"}:
                continue
            try:
                yield str(p.relative_to(target)), p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
    elif target.name.endswith((".tar.gz", ".tgz", ".tar")):
        with tarfile.open(target, "r:*") as tf:
            for m in tf.getmembers():
                if not m.isfile():
                    continue
                if Path(m.name).suffix.lower() not in TEXT_EXTS:
                    continue
                f = tf.extractfile(m)
                if f is not None:
                    yield m.name, f.read().decode("utf-8", errors="ignore")
    elif target.suffix.lower() == ".zip":
        with zipfile.ZipFile(target, "r") as zf:
            for name in zf.namelist():
                if name.endswith("/") or Path(name).suffix.lower() not in TEXT_EXTS:
                    continue
                yield name, zf.read(name).decode("utf-8", errors="ignore")
    elif target.is_file():
        yield target.name, target.read_text(encoding="utf-8", errors="ignore")
    else:
        raise FileNotFoundError(target)


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan repo/archive for PII, credentials, and local paths.")
    ap.add_argument("target", type=Path, help="Directory, file, .tar.gz, or .zip to scan")
    ap.add_argument("--max-show", type=int, default=25, help="Max sample hits to print per category")
    args = ap.parse_args()

    findings: dict[str, list[tuple[str, int, str]]] = {k: [] for k in PATTERNS}
    scanned = 0

    for rel, text in iter_sources(args.target):
        scanned += 1
        if rel.endswith(("scan_privacy.py", "test_scripts.py")):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if any(tok in line for tok in ALLOWLIST_SUBSTRS):
                check_keys = ("api_token", "at_password_literal")
            else:
                check_keys = tuple(PATTERNS.keys())
            for kind in check_keys:
                for m in PATTERNS[kind].finditer(line):
                    findings[kind].append((rel, lineno, m.group(0)))

    total = sum(len(v) for v in findings.values())
    print(f"Scanned {scanned} text files in {args.target}")
    for kind, hits in findings.items():
        print(f"  {kind:20s}: {len(hits)}")
        for rel, lineno, val in hits[: args.max_show]:
            masked = val[:4] + "***" + val[-3:] if kind == "api_token" else val
            print(f"    - {rel}:{lineno}: {masked}")
    return 1 if total > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
