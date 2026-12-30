#!/usr/bin/env python3
"""Audit .bib and optional .bbl / .tex files for common citation bugs.

Checks:
  1. Duplicate BibTeX keys or duplicate normalized titles
  2. Missing year or title fields, or placeholder titles (TBD / xxxx / generic LLM filler)
  3. Year newer than arXiv eprint YYMM year
  4. Duplicate 'arXiv:' strings across journal + volume
  5. 'and others' truncation (which renders as 'and 1 others' in some BibTeX styles)
  6. Rendered .bbl check for 'and 1 others' or doubled arXiv IDs
  7. Missing or uncited keys when --tex-dir is supplied

Usage:
  python3 scripts/check_bibtex.py references.bib --bbl main.bbl --tex-dir .
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", re.M)
CITE_RE = re.compile(r"\\cite[a-zA-Z*]*\s*(?:\[[^\]]*\]\s*)*\{([^}]+)\}")
PLACEHOLDER_TITLE_RE = re.compile(r"(?i)\b(?:tbd|todo|xxxx+|a powerful tool for)\b")


def split_entries(bib_text: str) -> list[tuple[str, str, str]]:
    matches = list(ENTRY_RE.finditer(bib_text))
    entries = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(bib_text)
        entries.append((m.group(1).lower(), m.group(2).strip(), bib_text[start:end]))
    return entries


def extract_field(block: str, name: str) -> str | None:
    m = re.search(rf"(?im)^\s*{name}\s*=\s*(\{{(?:[^{{}}]|\{{[^{{}}]*\}})*\}}|\"[^\"]*\"|\d+)", block)
    if not m:
        return None
    val = m.group(1).strip()
    if (val.startswith("{") and val.endswith("}")) or (val.startswith('"') and val.endswith('"')):
        val = val[1:-1]
    return re.sub(r"\s+", " ", val).strip()


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", t.lower())


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit BibTeX (.bib) and compiled .bbl files.")
    ap.add_argument("bib", type=Path, help="Path to .bib file")
    ap.add_argument("--bbl", type=Path, default=None, help="Optional compiled .bbl file")
    ap.add_argument("--tex-dir", type=Path, default=None, help="Optional directory containing .tex files")
    args = ap.parse_args()

    bib_text = args.bib.read_text(encoding="utf-8", errors="ignore")
    entries = split_entries(bib_text)
    print(f"Parsed {len(entries)} BibTeX entries from {args.bib}")

    issues: list[str] = []
    seen_keys: dict[str, int] = defaultdict(int)
    seen_titles: dict[str, list[str]] = defaultdict(list)

    for etype, key, block in entries:
        if etype in {"comment", "preamble", "string"}:
            continue
        seen_keys[key] += 1
        title = extract_field(block, "title")
        author = extract_field(block, "author")
        year = extract_field(block, "year")
        journal = extract_field(block, "journal") or ""
        volume = extract_field(block, "volume") or ""
        eprint = extract_field(block, "eprint") or ""

        if not title:
            issues.append(f"[MISSING_TITLE] {key}")
        else:
            seen_titles[norm_title(title)].append(key)
            if PLACEHOLDER_TITLE_RE.search(title):
                issues.append(f"[SUSPECT_TITLE] {key}: {title}")

        if not year:
            issues.append(f"[MISSING_YEAR] {key}")
        elif eprint and re.fullmatch(r"\d{4}\.\d{4,5}", eprint):
            ep_year = 2000 + int(eprint[:2])
            if year.isdigit() and int(year) > ep_year:
                issues.append(f"[YEAR_GT_EPRINT] {key}: year={year} vs eprint={eprint} (20{eprint[:2]})")

        if author and re.search(r"\band\s+others\b", author, re.I):
            issues.append(f"[AND_OTHERS_TRUNCATION] {key}: prefer complete author list over 'and others'")

        if "arxiv" in journal.lower() and "arxiv" in volume.lower():
            issues.append(f"[DUPLICATE_ARXIV_FIELD] {key}: both journal='{journal}' and volume='{volume}' contain arXiv")

    for k, cnt in seen_keys.items():
        if cnt > 1:
            issues.append(f"[DUPLICATE_KEY] {k} appears {cnt} times")
    for nt, ks in seen_titles.items():
        if len(ks) > 1:
            issues.append(f"[DUPLICATE_TITLE] keys={ks}")

    if args.bbl and args.bbl.exists():
        bbl_text = args.bbl.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"and 1 others", bbl_text):
            snippet = bbl_text[max(0, m.start() - 60): m.end() + 20].replace("\n", " ")
            issues.append(f"[BBL_AND_1_OTHERS] ...{snippet}...")
        for m in re.finditer(r"(arXiv:\d{4}\.\d{4,5}).{0,30}\1", bbl_text):
            issues.append(f"[BBL_DOUBLED_ARXIV] {m.group(0)}")

    if args.tex_dir and args.tex_dir.is_dir():
        cited: set[str] = set()
        for tf in args.tex_dir.rglob("*.tex"):
            txt = "\n".join(l.split("%", 1)[0] for l in tf.read_text(errors="ignore").splitlines())
            for m in CITE_RE.finditer(txt):
                for k in m.group(1).split(","):
                    if k.strip():
                        cited.add(k.strip())
        missing = sorted(cited - set(seen_keys.keys()))
        uncited = sorted(set(seen_keys.keys()) - cited)
        for k in missing:
            issues.append(f"[MISSING_FROM_BIB] cited in .tex but absent from .bib: {k}")
        if uncited:
            print(f"Info: {len(uncited)} uncited entries in .bib: {uncited[:15]}")

    if issues:
        print(f"\nFound {len(issues)} issue(s):")
        for item in issues:
            print("  -", item)
        return 1
    print("OK: 0 BibTeX/BBL issues found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
