# 6-Gate Pre-Submission Audit Checklist

Run all 6 gates before every **arXiv submission**, **camera-ready upload**, or **public repository / dataset release**. Every P0 failure is a hard release blocker.

---

## Gate 1 — Asset & Run Freeze (Single Source of Truth)

- [ ] **Unique official run directory:** Separate official benchmark runs from exploratory, ablation, or failed runs. Never mix runs with different resolutions, decoding modes, or hyperparameters in the same results directory.
- [ ] **Provenance manifest (`manifest.json`):** Record exact `source_run` ID, exact model identifier (including variant suffix such as `Base` / `Large` / `Instruct` / `Reasoning` and API snapshot date), input resolution, prompt variant, decoding/sampling config, sample counts, and **SHA-256 digest** of every raw prediction/output file.
- [ ] **Explicit exclusions:** Document any failed or exploratory runs excluded from the main table inside `manifest.json` so exclusions are transparent and auditable.
- [ ] **Immutable git tag:** Tag the exact commit matching the released results and verify the tag matches `main` HEAD and all manifest SHA-256 digests.

---

## Gate 2 — Anti-Fabrication Forensics, Metric Implementation & Table Arithmetic

- [ ] **Data fabrication & falsification forensics (run `scripts/check_fabrication.py`):**
  - **Raw-to-table lineage:** Every reported table cell and plotted coordinate must be independently recomputable from archived raw predictions, training logs, or checkpoints with matching sample count `N` and `SHA-256` digests.
  - **GRIM / granularity feasibility test:** Verify reported percentages and means are mathematically achievable for the stated sample size `N` (e.g., `51.2%` is mathematically impossible for `N=40`, immediately revealing rounding drift or altered numbers).
  - **Cross-model copy-paste / duplicated run detection:** Check pairwise prediction and `raw_text` overlap across distinct models and seeds; flag identical file hashes, suspiciously high verbatim overlap, duplicated `task_id`s, missing/padded rows, or zero-variance multi-seed claims.
  - **Log & plot authenticity:** Check raw logs for realistic non-zero token counts/latencies and monotonic timestamps; verify plotted coordinates in TikZ/matplotlib scripts match reported tables verbatim; verify qualitative figures are not duplicated across methods or datasets.
  - **Baseline fairness (anti-sabotage / anti-cherry-picking):** Confirm baselines were not silently degraded via fewer sampling steps, unfavorable hyperparameters/batch sizes, weaker prompts, or outdated checkpoints without explicit disclosure.
- [ ] **Unit-test every custom metric & parser with hand-calculated counterexamples:**
  - Test rank/permutation metrics with explicit swaps (ensure chronological index lists are inverted to item-rank vectors when required), test fallback regex parsers against free-form refusals (e.g., `"cannot decide"` must not match option `"A"`), and document string normalization rules.
- [ ] **Script-generated tables only (no manual transcription):**
  - Generate every main and appendix table directly from frozen raw outputs using **single-step rounding** from exact counts (never round `xx.xx` → `xx.x`).
  - Auto-compute `\textbf{}` (best) and `\underline{}` (second-best) per column and state the highlight convention in captions.
- [ ] **Four-way consistency check:** Verify every headline number matches identically across (1) Abstract & Main Text, (2) Main & Appendix Tables/Figures, (3) Bootstrap/CI center values (observed point estimates, not shifted resample means), and (4) Repository `README.md` & `results/` CSV/JSON tables.

---

## Gate 3 — External Baselines & Bibliography Audit

- [ ] **External baseline verification:** For every number cited from another paper, verify against the primary PDF/HTML:
  - Exact model variant suffix (`Instruct` vs. `Reasoning`, parameter size, training epochs)
  - Exact evaluation harness, sampling steps, guidance scale, and resolution
  - Zero copy-paste row shifts across table rows
- [ ] **BibTeX hygiene (never let an LLM write citations from memory):**
  - Run `python3 scripts/check_bibtex.py` on `.bib` and `.bbl`.
  - Verify acronym-sharing papers are not swapped (e.g., two different papers sharing the same short acronym across different subfields).
  - Inspect titles for LLM hallucinations or unfilled placeholders (`xxxx`, `TBD`).
  - Avoid `and others` truncation in BibTeX styles that count `others` as one author (rendering `"and 1 others"`); supply full author lists instead.
  - Check for duplicate `arXiv:` strings (`journal` + `volume`), wrong years (`year > eprint` year), missing `{...}` proper-noun protection, and proper citation of prior conference versions in journal extensions.

---

## Gate 4 — Code, README & Privacy Hygiene

- [ ] **Clean-room README walkthrough:** In a fresh temporary directory, verify every documented file path, YAML config, CLI flag, environment file (`environment.yml` vs. `.yaml`), `LICENSE` file/badge match, and external URL (`HTTP 200`, no `401` or dead links).
- [ ] **Import & CLI smoke test:** Run `python3 -m py_compile`, `pytest -q`, and verify scripts run cleanly from repository root (including optional CLI flags and no silent `pass` stubs contradicting comments).
- [ ] **Zero-tolerance privacy & credential scan (repo + git history + Release tarballs):**
  - Run `python3 scripts/scan_privacy.py` on the repo AND every downloadable Release archive (`.tar.gz` / `.zip`).
  - Inspect raw dataset/prediction fields for real or demonstration **emails**, **phone numbers**, **passwords/credentials** (including non-TLD `Word@digits` patterns and typo variants), **API tokens**, and **local/cluster filesystem paths**.
  - If deterministic redaction is applied, re-verify **0 metric drift** and update all manifest SHA-256 digests.

---

## Gate 5 — Process Claims vs. Verifiable Evidence

Re-read Abstract, Method, Setup, Limitations, and Ethical Considerations sentence by sentence and ask for every process claim: *"If a skeptical reviewer demands proof from the repo/archive right now, can I produce it?"*

- [ ] **Prompt & decoding parity:** If hosted APIs use compact prompt rewrites or provider-specific reasoning controls that differ from local models, disclose them explicitly and expose a toggle flag.
- [ ] **Run counts & seeds:** Never confuse `N` random seeds + `1` mean aggregate row with `N+1` independent runs.
- [ ] **Human inspection / quality control:** Only claim exhaustive item-level manual filtering if an audit log or exclusion record exists; otherwise state the automated pipeline and inspection scope accurately, and check frozen splits for duplicate/degenerate items (identical paths or byte-identical image SHA-256 hashes).
- [ ] **Release scope accuracy:** Never claim "weights of multiple sizes" or "complete reproduction scripts" unless those exact files are live and verified.
- [ ] **Publication status:** Keep `README.md` and PDF headers aligned with actual publication status (e.g., preprint, peer-reviewed paper, or exploratory research note).

---

## Gate 6 — Clean Dual-Mode Build & Independent Adversarial Review

- [ ] **Dual-mode arXiv ZIP check:** Run `bash scripts/verify_arxiv_zip.sh <archive.zip> <main.tex>` to confirm:
  - Archive includes all figures, `.sty`, `.bst`, `.bib`, AND precompiled `.bbl` (with zero `.aux/.log/.pdf` build artifacts).
  - **Mode A (arXiv pure `pdflatex` with `.bbl`)**: 0 errors, 0 undefined citations/references.
  - **Mode B (fresh `pdflatex + bibtex` without `.bbl`)**: 0 errors, 0 undefined citations/references, identical page count.
- [ ] **Clean-context independent audit:** Launch a **brand-new, zero-context AI session** using [`PROMPTS.md`](PROMPTS.md) so inherited assumptions cannot bias verification. Resolve all P0/P1 findings before submitting.
