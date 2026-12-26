# Working on irspec: a guide for future Claude sessions

irspec turns IR spectra (OMNIC `.SPA`, NIST WebBook `.jdx`, SDBS/book pictures) into tidy CSVs,
peak lists and report-ready figures (PDF, PNG, TIFF, SVG). Public: github.com/aliperdehan/irspec,
PyPI `irspec`. The README is the user documentation; this file is how to work on it.
It began as eight scripts of the `nulabreport` package, which now loads `irspec.sty` from here and has no tools of
its own. Read `PROVENANCE.md` for where the code came from.

## Rules that came from the author

- **Commit first.** `git status` clean before a change. Commit and push only when asked.
  Commit messages end with the attribution line the session's system reminder gives.
- **Paths in commands.** Never type `/Users/<name>/...` in a shell command or script (the author
  shares screenshots): `~/...`, `$HOME/...`, `Path.home()`. Claude Code's own scratchpad and
  notes folders contain the user name and that is accepted: use the exact path from the system prompt,
  never a wildcard (one once picked another session's folder). Pipe output that shows full paths through
  `sed "s#$HOME#~#g"`.
- **Never `rm` with a wildcard**; list, then delete by explicit name. The shell tool is `Bash`.
- **Do not `pip install` into the system python** (Homebrew's, externally managed) unasked. The
  author runs the checkout through a shell alias: `PYTHONPATH=src python3 -m irspec ...`. Use a
  throwaway venv in the scratchpad for anything that needs an install.
- **Data.** The published samples are the author's own: `tests/data/PHENACETIN_CRUDE_LR1-2.SPA`
  (the `.jdx` fixtures are generated from it by `tests/make_fixtures.py`), and, approved by the
  author 2026-11-11, `uvvis.vspd`, `quant_510nm.vqud` and `quant_540nm_blocks.vqud`, anonymised
  (`tests/data/README.md`: which rows are the author's, what was blanked; `tests/anonymise_ole.py`),
  and, approved by the author 2026-11-14, `gc_lab4.RAW` (the author's group's GC run, three
  strings blanked).
  The other groups' rows in those instrument files, the `.vqut` template (it names classmates) and
  the scrub settings (they hold the instrument serial number and the institution) stay out. Never
  add a classmate's file, an instructor's images, or a page of a textbook. `irspec palleros`
  works on the user's own book PDF. Every new instrument file is checked for names first, in
  every OLE stream and in the raw bytes. The coursework folders (OneDrive,
  `LR6/...`) are read-only: copy to the scratchpad and run there. `IRSPEC_LR6_IR=<LR6/ir>` turns on
  three oracle tests that compare with the author's hand-made CSVs byte for byte.
- **Measure, never guess.** Constants in `layout.py` were measured on the TeX figure; say how
  when you change one. Mutation-check a new test (break the code, see the test fail) before
  trusting it.

## Layout

```
src/irspec/   cli.py (the `irspec` command), session.py (the one command most people use),
              ir_organize.py (filing + manifest + markdown; session reuses its functions),
              spa_tool, spa_peaks, jdx_tool, ir_digitize, ir_corr, absorbance_to_transmittance,
              absorptivity_to_absorbance (the original eight, long docstrings = their manuals),
              figure.py (Figure, figures.json, SPEC_VERSION), texout.py (markdown + plain TeX),
              export.py (PNG/TIFF/SVG from the PDF), plot.py + mpl.py + data/irspec.R (the
              TeX-free backends), layout.py (shared geometry), fonts.py,
              gui.py + gui_server.py + gui_api.py + data/gui/ (`irspec gui`; docs/design/gui.md),
              kinds.py (the registry of plot kinds: each kind's axis, frame, ticks, macro,
              folders and its process/load/load_saved/pick functions; a new kind is an entry
              there), uvvis.py (the UV-Vis kind's functions), gc.py (the GC kind's functions), vspd_tool, vqud_tool (the
              Shimadzu readers, `irspec vspd`/`vqud`), gc_tool (the Thermo Xcalibur
              GC reader and processing tool, `irspec gc`),
              spectrum_digitize (`irspec spectrum`: digitize MS and NMR spectrum pictures into CSVs, peak tables and TeX calls),
              tlc_contour (`irspec tlc`: turn TLC plate images or PDF pages into black-line contour PNGs),
              gel_tool (`irspec gel`: measure synthetic or photographed gels, calibrate band masses and write labelled figures),
              scan_clean (`irspec scan`: straighten and clean page photos into PNGs and size-budgeted JPEGs),
              data/irspec.sty (copy of tex/irspec.sty), data/fonts/ (STIX Two, SIL OFL 1.1)
tests/        unittest; PYTHONPATH=src python3 -m unittest discover -s tests   (~1 min)
              test_differential.py compares 16 commands with tests/data/differential_expected.json
              (what the original scripts did; re-record with --record DIR from the git tag
              `legacy-oracle`)
```

## Things that bit before

- **A mutation harness must run the tests with `sys.executable`**, and run them unmutated first
  (they must pass). One that called `python3` with a trimmed `PATH` got `/usr/bin/python3`, which
  has no numpy: every mutant "failed" on the import, and the checks of 0.2.1-0.2.3 proved nothing
  until they were re-run (2026-11-11). Count an import error as a broken harness, not a catch.

- **Edit `tex/irspec.sty` and copy it to `src/irspec/data/irspec.sty` for the wheel.**
  A test checks that the two files are byte-identical.
- **One name, one pdfmd lookup**: `ir_organize.find_pdfmd` (`--pdfmd`, `$PDFMD`, `pdfmd` on PATH).
  No author-specific path belongs in this public code. `pdfmd` is only a shell alias on the author's
  Mac; `~/.local/bin/pdfmd` is a wrapper that makes it a command.
- **`session --build auto`** uses pdfmd when available, else plain lualatex. Both use the bundled
  `irspec.sty`; the run prints which builder it chose. Test each build mode explicitly.
- **A reference spectrum (jdx/, img/) is `plain/NAME.csv`; an instrument one is
  `plain/STEM_plain.csv`.** Deliberate, documented; do not unify.
- **`session.organize` keeps `manifest.json`, `cas_names.json` and `figures.json` in place**; a
  generated file filed into `other/` on the second run was a real bug.
- **Everything is %Transmittance on the figures.** Absorbance (jdx) and QUANT-IR absorptivity are
  converted on purpose; QUANT-IR needs `peak_a` or `cl` in the manifest and irspec must never invent
  a path length.
- **A failed calibration or redraw check in `digitize` stops the session** (names the log in
  `check/`). `--palleros` with `check` makes the book's printed bands the peak list; a
  hand-edited `peaks` in the manifest always wins.
- **matplotlib needs `text.hinting: none`** to match TeX label widths (21.76 pt vs 21.7). The y
  frame rule measured on the TeX figure: bottom = base - 0.0985 x range, top = max + 0.0017 x range
  (`layout.py`); tick spacing differs from pgfplots (documented: "same figure, not same pixels").
- **Fonts**: STIX Two is used when installed, else the bundled copy (matplotlib `addfont`, R
  `systemfonts::register_font` from `fonts/` beside the script, lualatex via `irspec-fonts/`).
  `IRSPEC_BUNDLED_FONTS=1` forces the bundled ones for tests. R's pdf/svg need a cairo build
  (macOS CRAN R: XQuartz).
- **`python -m irspec` works** (`__main__.py`), which is how the alias and the tests run it.

## Versioning and releasing (README "Versioning" is the rule)

`0.MINOR.PATCH` until 1.0. `SPEC_VERSION` (figure.py) is separate and changes only when the
figures.json/manifest format breaks. `__version__` lives in `src/irspec/__init__.py` only.

Release: bump + `CHANGELOG.md` entry (a `## vX.Y.Z — date` heading; `tests/test_docs.py` checks the
version is in the changelog) in one commit on `main`; tests green; then
`git tag -a vX.Y.Z -m "irspec X.Y.Z" && git push origin vX.Y.Z`. The tag starts
`.github/workflows/publish.yml` (tag must equal `__version__`; tests; build; upload by PyPI
trusted publishing: the pending/registered publisher is this repo, `publish.yml`, environment
`pypi`: do not rename either). **Never move or re-push a published tag**; a PyPI file cannot be
replaced, fix forward with the next patch. nulabreport needs an `irspec.sty` of 2026-12-04 or later and pins
no version.

**One version per landed slice** (the author's choice, 2026-11-11, pdfmd's convention): a slice
that is committed gets its own patch bump (`0.2.N`) and its own `## v0.2.N — date` changelog
heading in the same commit, whose subject starts with the version: `v0.2.N: what changed` (the author, 2026-12-23, the same
in every repository). A push (when the author asks) tags only the newest version, so
PyPI gets that one; the versions in between stay changelog headings with no tag and no upload
(the author, 2026-11-11: "push and tag the latest one instead of every one"). No
`## Unreleased` pile. A new minor only for a break, or for a new line of work the author
opens (README "Versioning"; 2026-11-13: "gc tool can become 0.3.x series", so the GC port is
0.3.0 and the GC slices after it are 0.3.N). Tell the author when a new minor line seems due.

**Tests-only commits are not versioned either, but they are recorded** (the author, 2026-12-14, the same rule in pdfmd, nulabreport and irspec): a commit that changes only tests or scripts under `tests/` keeps `__version__` (and the TeX style's version) and gets a LETTERED changelog entry under the current version (`## v0.6.8a — date`, then `b`, `c`; subject `v0.6.8a: ...`), with its "Pre-edit state" line; only a shipped change bumps the patch.

**Documentation-only commits are not versioned** (the author, 2026-12-13, the same rule as nulabreport's): a commit
that changes only the README, `docs/`, gallery images or the manual's prose gets no patch bump, no `CHANGELOG.md`
entry and no lettered entry; the README and the wheel's description catch up at the next release. Subject style:
`Add a README gallery of irspec figures (docs only, no version bump)`.
README images use absolute `raw.githubusercontent.com/.../main/` URLs so the PyPI page shows them.

CI (`test.yml`): Linux and macOS, Python 3.9 and 3.13; tests that need lualatex, R, poppler or
MuPDF skip themselves, so a green CI does not cover the TeX/R paths: run the suite locally with the
tools installed before releasing.

## Where the open work and the design are

`TODO.md`: open work only, one line per item, each ending with its design. The commit that does the work deletes the line.
`docs/design/`: what holds and why, and the design of what is open: `commands.md` (with the principles for every command),
`tex-package.md`, `plot-kinds.md`, `gui.md`, `collection.md`. Read the file before working in its area and change it in the
same commit as the code. An open design is a heading whose text starts "Not built", "Not fixed", "Not decided", "Not
verified" or "Idea"; `tests/test_docs.py` fails when no TODO line names it, or a line names a heading that is not there.
Finished work is told in `CHANGELOG.md`, not there.
`docs/schema.md`: every key of `manifest.json`, `figures.json` and the `--json` output (`tests/test_json.py`
fails when a key irspec prints is not in it: add the key there in the same commit).

## Where the history is

`CHANGELOG.md` (user-facing), `PROVENANCE.md` (the oracle), git tags `legacy-oracle` (last commit
with `legacy/`) and `v0.1.0`.
