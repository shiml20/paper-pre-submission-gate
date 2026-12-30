# Common Failure Patterns in ML Paper & Code Releases

A field guide to frequent, non-malicious engineering and reporting slippages that trigger serious concern during peer review or open-source audits—and how to eliminate them permanently.

---

## 1. "Paper Drift" — Prose Describes an Idealized Pipeline Rather Than Final Code

| Failure Pattern | Typical Root Cause | Permanent Prevention |
| --- | --- | --- |
| Commented safeguard (e.g., deduplication or filtering) is a no-op `pass` in code | Drafted early, forgotten before data freeze | Search loaders & evaluators for `pass`/`TODO`/`FIXME`; require unit tests for every claimed filter |
| Paper claims "verbatim identical prompts" while API wrappers silently rewrite text | Late engineering change to reduce API tokens or disable verbose CoT | Expose rewrites via explicit CLI/config flags and log `prompt_variant` in `manifest.json` |
| Reporting `N+1` runs when there were `N` seeds plus `1` summary mean row | Counting table rows instead of seed directories | Mark aggregate rows explicitly (`record_type: "aggregate"`) |
| Overstating informal spot-checking as exhaustive manual filtering | Polishing prose without checking archived audit logs | Match wording strictly to verifiable logs; scan frozen splits for duplicate paths and image hashes |

---

## 2. Manual Table Transcription & Batch Mixing

| Failure Pattern | Typical Root Cause | Permanent Prevention |
| --- | --- | --- |
| Mixing ablation runs (different resolution or decoding mode) into the main results folder | Multiple sweeps writing into one shared directory | Isolate each sweep in an immutable directory; build `results/final/` via one allowlisted script |
| 0.1 pp rounding mismatches or GRIM-impossible percentages | Two-step rounding (`xx.xx` CSV → `xx.x` LaTeX) | Compute rounded percentages directly from raw `correct / total` counts in one step |
| Stale prose numbers or wrong `\textbf`/`\underline` highlights | Updating one table after a late rerun without updating captions/text | Auto-generate LaTeX tables and cross-check prose values against table cells |
| Copying the wrong model variant or adjacent row from an external paper | Manual copy-paste from PDF tables | Store external baselines in structured YAML/JSON annotated with arXiv ID, table number, and exact model suffix |

---

## 3. Silent Metric & Parser Bugs

- **Permutation / rank-inversion bugs:** Computing rank correlation directly on chronological index lists rather than item-rank inverse permutations still returns `1.0` on exact matches, hiding large errors on imperfect predictions.
- **Overly greedy fallback parsers:** Scanning individual characters (`A`–`D`) in free-form text can silently match ordinary English letters inside refusals like `"cannot decide"`.
- **Prevention:** Write unit tests with **non-trivial hand-solved counterexamples** for every metric and parser.

---

## 4. Upstream PII & Credentials Leaking into Public Predictions

- Public interaction datasets frequently contain realistic demonstration emails, phone numbers, and login passwords inside input/value fields.
- Narrow regexes easily miss non-TLD password literals (`Word@digits`) or model-hallucinated typo variants of those passwords.
- **Prevention:** Scan **every field** of every release file with `scripts/scan_privacy.py`, confirm **0 hits**, verify **0 metric drift** after deterministic redaction, and keep git tags + `manifest.json` + `SHA256SUMS.txt` synchronized.

---

## 5. LLM-Assisted BibTeX & arXiv Packaging Traps

- **BibTeX errors:** Swapping two papers that share an acronym, LLM-hallucinated paper titles, doubled `arXiv:` strings across `journal` and `volume`, wrong years, and `and others` rendering as `"and 1 others"` in BibTeX styles that count `others` as an author.
- **arXiv ZIP breakage:** Forgetting `.bbl` (or `.bib`/`.bst`), or excluding `*.pdf` globally and accidentally stripping PDF figures.
- **Prevention:** Always run `scripts/check_bibtex.py` and `scripts/verify_arxiv_zip.sh` before uploading.

---

## 6. Confirmation Bias in Self-Review

- Authors and AI sessions sharing prior fix history routinely miss subtle leftover flaws (one missed credential, one stale tag, one wrong underline).
- **Prevention:** Always conclude with a **fresh, zero-context adversarial review** (`PROMPTS.md`).
