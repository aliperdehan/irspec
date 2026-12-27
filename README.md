<img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/logo/irspec.svg" width="96" alt="irspec logo">

# irspec

Infrared spectra for chemistry students. Put the files from the instrument, from
NIST WebBook or from SDBS in a folder, run one command, and get tidy CSVs, peak
lists and report-quality figures (PDF, PNG, TIFF, SVG) back.

![An IR spectrum of phenacetin, drawn by irspec](https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/example-phenacetin.png)

*Above: the author's own phenacetin spectrum, from `irspec session` with
`--formats png`.*

```
irspec session my_lab_folder/ --formats png,svg
```

**Contents:** [Status](#status) · [What it does](#what-it-does-and-what-it-does-not) ·
[Gallery](#gallery) ·
[Install](#install) · [Quick start](#quick-start) · [Inputs](#session-inputs) ·
[Calibration curves](#calibration-curves) ·
[Names](#names) · [CSV files](#csv-files) · [Manifest](#the-manifest) · [Editing](#editing-the-manifest-irspec-edit) ·
[Window](#in-a-window-irspec-gui) ·
[Pictures](#pictures-png-tiff-svg) · [Without TeX](#drawing-without-tex-matplotlib-and-r) ·
[PDF build](#how-the-pdf-is-made) · [All commands](#the-other-commands) ·
[Trust](#can-i-trust-the-output) · [Versioning](#versioning) · [Roadmap](#roadmap) ·
[Development](#development) · [Licence](#licence)

## Status

**Alpha.** The command line and the folder layout below are tested. Before 1.0,
a new minor version may change them. Pin the minor version if something depends
on irspec. Use the command line for scripts that depend on irspec. The Python
interface may change before 1.0. See [Versioning](#versioning) and `CHANGELOG.md`.

## What it does, and what it does not

It does:

- read the Thermo OMNIC `.SPA`/`.SPG` files of a Nicolet iS5 FTIR (the instrument it was
  written for; other OMNIC files are read the same way, but only this one is tested),
  NIST WebBook `.jdx` (JCAMP-DX) files, and spectra that exist only as a picture
  (SDBS plots) by reading the trace off the image;
- write each spectrum as two CSVs (see [CSV files](#csv-files)), pick its peaks
  and draw it with the labels kept apart;
- put every spectrum on the same axis, **%Transmittance**: an Absorbance
  spectrum is converted on purpose, never mixed in silently;
- make a PDF with one spectrum per landscape page, and PNG/TIFF/SVG copies of
  each page named after the spectrum;
- or draw the same figures without TeX, with matplotlib or with R (ggplot2), if
  you would rather have those ([below](#drawing-without-tex-matplotlib-and-r));
- read Shimadzu LabSolutions UV-Vis files (a UV-2600): a `.vspd` spectrum as a CSV with the
  peak picks stored in it (`irspec vspd`), and the quantitation tables of a `.vqud`
  (standards, unknowns and the calibration line) as CSVs (`irspec vqud`). Sessions draw
  [UV-Vis scans](#uv-vis-scans) alongside IR spectra and write [calibration curves](#calibration-curves)
  as LaTeX snippets for reports;
- digitize MS and NMR spectrum pictures into CSVs, peak tables and TeX calls (`irspec spectrum`);
- turn TLC plate images or PDF pages into black-line contour PNGs (`irspec tlc`);
- measure synthetic or photographed gels, calibrate band masses and write labelled figures (`irspec gel`);
- straighten and clean page photos into PNGs and size-budgeted JPEGs (`irspec scan`);
- read Thermo Xcalibur `.RAW` gas chromatograms (`irspec gc`): acquisition details,
  archival and plain CSVs, trimming, baseline correction, excluded ranges,
  peak areas and report tables, verification and batch Markdown.

It does not interpret spectra, assign bands or identify compounds. The peak
labels are wavenumbers; deciding what a band is stays your job. Peak picking is a
convenience, and the manifest lets you correct it ([below](#the-manifest)).

## Gallery

Every figure here is drawn by irspec (through `irspec.sty`, so it is vector in the PDF and
carries the report's fonts). The data are synthetic, except the two IR scans in the first
row, which are the author's own. `docs/gallery/README.md` lists the source of each one.

<table>
<tr>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/ir-compare.png" width="400" alt="Two IR spectra, stacked"><br><sub><code>\irspectrumcompare</code>: two spectra, independent y-scales (the author's own scans)</sub></td>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/ir-overlay.png" width="400" alt="Three IR traces on one axis"><br><sub><code>\irspectrumoverlay</code>: traces on one axis, colours per trace</sub></td>
</tr>
<tr>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/nmr-1h.png" width="400" alt="Proton NMR with insets"><br><sub><code>irspec spectrum</code>: a printed <sup>1</sup>H spectrum, with multiplet insets and integrals</sub></td>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/nmr-13c-inset.png" width="400" alt="Carbon NMR with an inset"><br><sub><code>irspec spectrum</code>: a <sup>13</sup>C spectrum with the expansion inside the plot</sub></td>
</tr>
<tr>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/ms.png" width="400" alt="Mass spectrum"><br><sub><code>kind=ms</code>: an EI mass spectrum, labelled by m/z</sub></td>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/gc-stack.png" width="400" alt="Two gas chromatograms stacked"><br><sub><code>\chromatogramstack</code>: GC runs with named peaks</sub></td>
</tr>
<tr>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/gel.png" width="400" alt="SDS-PAGE gel with labels"><br><sub><code>irspec gel</code>: lanes, ladder sizes and an arrow, written beside the image</sub></td>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/uvvis.png" width="400" alt="UV-Vis absorption band"><br><sub><code>kind=uvvis</code>: a UV-Vis scan, peak labelled by wavelength</sub></td>
</tr>
<tr>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/titration.png" width="400" alt="Titration curve"><br><sub><code>kind=titration</code>: a plot kind, defined in a few lines</sub></td>
<td align="center" valign="top"><img src="https://raw.githubusercontent.com/aliperdehan/irspec/main/docs/gallery/calibration.png" width="400" alt="Calibration line with an unknown"><br><sub><code>irspec calibrate</code> and <code>\irspeccalibration</code>: fit, equation and unknown guides</sub></td>
</tr>
</table>

The reports these figures go into are shown in the
[nulabreport gallery](https://github.com/aliperdehan/nulabreport#gallery), one dummy
report per house style.

## Install

Needs Python 3.9 or newer.

```
pip install irspec       # or: pipx install irspec
irspec --version         # python -m irspec --version does the same
```

From a checkout of [the repository](https://github.com/aliperdehan/irspec) instead:
`pip install .` (or `pip install -e .` while developing).

This pulls in numpy, scipy, Pillow and olefile (for the UV-Vis files). The rest are programs irspec calls, and
only the ones for the output you ask for are needed:

| You want | Needs | macOS | Debian/Ubuntu |
|---|---|---|---|
| a PDF | `lualatex` with pgfplots (TeX Live or MacTeX) | `brew install --cask mactex-no-gui` | `apt install texlive-full` |
| PNG, TIFF, SVG | poppler (`pdfinfo`, `pdftoppm`, `pdftocairo`) | `brew install poppler` | `apt install poppler-utils` |
| SVG with editable text | MuPDF (`mutool`) | `brew install mupdf-tools` | `apt install mupdf-tools` |
| matplotlib figures (`irspec plot`, `irspec process --plot`) | the matplotlib package: `pip install ".[matplotlib]"` | | |
| R figures (`irspec plot --backend r`) | R with `ggplot2`, `jsonlite`; `ragg`, `svglite` recommended | `brew install --cask r` | `apt install r-base` |
| `tlc` with PDF input | `pdftoppm` (poppler) | `brew install poppler` | `apt install poppler-utils` |
| `irspec palleros` PDF input | `pdfimages` and, for `auto`, `pdftotext` (poppler) | `brew install poppler` | `apt install poppler-utils` |
| `digitize --omnic` | `tesseract` | `brew install tesseract` | `apt install tesseract-ocr` |

The figures use the font STIX Two when it is installed. When it is not, they use
the copies bundled with irspec (see [Licence](#licence)), so a figure looks the same
on a machine that does not have the font. If a program is missing, irspec says which one
and what to install instead of failing with a traceback.

On macOS the Homebrew `python3` refuses a bare `pip install` ("externally
managed environment"); use a virtual environment
(`python3 -m venv ~/irspec-venv && ~/irspec-venv/bin/pip install .`) or `pipx`.

## Quick start

1. Make a folder and drop the files in it. Loose files are sorted for you:
   `.SPA`/`.SPG` into `SPA/`, `.jdx` into `jdx/`, `.vspd` and `.vqud` into `uv/`,
   and `.RAW` into `gc/`. Other loose inputs go to `other/`.
   **Pictures are the exception**: put an SDBS plot (`.gif`, `.jpg`, `.png`,
   `.bmp`) in `img/` yourself, because a screenshot of the instrument and a
   published plot are both "an image" and irspec cannot tell which you mean.
2. Run it:

   ```
   irspec session my_lab_folder/
   ```

3. Look at the PDF it wrote, then fix whatever you disagree with in
   `manifest.json` (a title, a peak) and run the same command again. A re-run
   keeps your edits.

After a run on one `.SPA` file the folder looks like this:

```
my_lab_folder/
  SPA/PHENACETIN_CRUDE_LR1-2.SPA            the file, moved here
  csv/PHENACETIN_CRUDE_LR1-2.csv            archival CSV
  plain/PHENACETIN_CRUDE_LR1-2_plain.csv    the CSV the figure reads
  manifest.json                             titles, peaks, per-spectrum settings
  figures.json                              the figures as the drawing backends read them
  ir_my_lab_folder.md                       the figure list, for pdfmd
  ir_my_lab_folder.tex                      the same for plain lualatex  (--build latex)
  ir_my_lab_folder.pdf                      the figure PDF, one spectrum per page
  figures/PHENACETIN_CRUDE_LR1-2.png        with --formats (from the PDF)
  figures/matplotlib/..., figures/r/...     with irspec plot
```

The base name `ir_...` is `ir_<dd-mm>` when the folder's name contains a date
(`own-29.09` gives `ir_29-09`), else `ir_` and the folder's name. It starts with the folder's
kind: `uvvis_` for a folder of UV-Vis scans, `gc_` for chromatograms, and `figures_` for a
folder that holds several kinds.
`--md-name NAME` chooses it yourself.

### Options of `irspec session`

| Option | Meaning |
|---|---|
| `--dry-run` | print the file moves and stop |
| `--setup` | only sort the loose files into their folders and write `manifest.json`, ready for `irspec edit`; no CSVs, no figures. A later run goes on from there |
| `--unsort` | move the sorted files back to where they lay. `manifest.json` and everything irspec made stay, so your titles and peaks are kept. The list of what was moved is in `.irspec-sorted.json` in the folder. Nothing is written over: a file whose old place is taken stays, and irspec says so |
| `--preview` | `--dry-run`, and then every spectrum drawn as text with its peaks and the names it will get; writes nothing, see [Preview a whole folder](#preview-a-whole-folder-before-filing) (takes `--width`, `--height`, `--ascii`, `--json` as `irspec preview` does) |
| `--json` | one JSON object on stdout instead of the report (the moves, every spectrum with its peaks and ymin, the files written, how the build went); the usual progress lines go to stderr. Keys: [`docs/schema.md`](docs/schema.md) |
| `--build auto\|pdfmd\|latex\|none` | how the PDF is made (`--no-pdf` is `none`); the run says which build it used, see [How the PDF is made](#how-the-pdf-is-made) |
| `--pdfmd PATH` | the `pdfmd` to use (otherwise `$PDFMD`, else `pdfmd` on the PATH) |
| `--sort time\|name` | order of new files (modification time by default) |
| `--title STEM=TITLE` | set a caption from the command line (repeatable) |
| `--md-name NAME` | base name of the `.md`/`.tex`/`.pdf` |
| `--formats LIST`, `--dpi N` | also write PNG/TIFF/SVG, see [Pictures](#pictures-png-tiff-svg) |

## Session inputs

| Source | Goes in | What happens |
|---|---|---|
| The lab's own instrument file (`.SPA`, `.SPG`) | `SPA/` | decoded directly (checked against a Spectragryph export to 0.0000 %T); peaks picked |
| NIST WebBook `.jdx` | `jdx/` | **Transmittance** is rescaled 0–1 → 0–100; **Absorbance** is converted to %T; **QUANT-IR gas-phase** files (absorptivity, not an absorbance) need `peak_a` or `cl` in the manifest, see below |
| A spectrum published only as a picture (SDBS) | `img/` | the trace is read off the image and drawn back over it as a check; a failed calibration or redraw check **stops the run** and names the log in `check/` |
| A Shimadzu UV-Vis scan (`.vspd`) | `uv/` | absorbance against wavelength with stored peak picks |
| Shimadzu quantitation data (`.vqud`) | `uv/` | calibration tables, fit and [report snippet](#calibration-curves) |
| A Thermo Xcalibur chromatogram (`.RAW`) | `gc/` | detector signal against time with labelled peaks and integration tables |

`.jdx` files that use JCAMP's compressed number formats (SQZ/DIF/DUP) are
refused with a message rather than decoded wrongly.

### UV-Vis scans

A Shimadzu LabSolutions `.vspd` (a UV-2600 scan) in the folder is filed into `uv/` and drawn as
a UV-Vis figure: absorbance against wavelength over the scan's own range (nulabreport's
`\labplot[kind=uvvis]`). It stays absorbance; the %T rule is IR's. Its CSVs are
`csv/STEM.csv` and `plain/STEM.csv` (the same file: `wavelength,absorbance`, ascending, as
`irspec vspd convert` writes). Its peaks are the peak picks stored in the file, in LabSolutions
(irspec does not pick UV-Vis bands itself: no pick, no label); the first run writes them into the
manifest as `peaks`, where they are edited as IR's are, and each is labelled above its band.
The figure gets the `ymax` that leaves room for those labels unless the manifest sets one;
`xmin`/`xmax` crop it, and then the picks outside the crop are left out. `irspec edit … peak`
edits these picks too (see below). `irspec plot` draws UV-Vis figures too, with matplotlib or R.
A folder may hold IR and UV-Vis spectra together.

### Gas chromatograms

A Thermo Xcalibur `.RAW` (any letter case) in a session is filed into `gc/`. It gives
`csv/STEM.csv` (the archival Xcalibur export), `plain/STEM_plain.csv` (`time,signal`),
and a landscape chromatogram with named peaks above the trace. These are the same CSVs,
analysis and TeX blocks as `irspec gc batch`. IR, UV-Vis and GC files may share a folder.

Name requested peaks in `compounds` (`"2.84=Methanol,3.02=Ethanol"`) and the solvent in
`solvent` (`"3.30=Acetone"`); without requests, peaks are picked automatically. GC refuses
`peaks`, which keeps its `[x, label_y]` shape for other kinds. Optional keys are `title`,
`baseline` (`"auto"`, `"flat[:min]"`, `"none"`, or anchor times such as `"2.5,4.5,6.6"`),
`min_prominence` (20 times the noise sigma), `window` (0.08 min), `ymin`, `ymax`, `xmin`, `xmax`, `axis`
(an override of the detector's y label), and `known` (`"Methanol=6.67,..."`, for tables).
The first run does not store peak picks or analysis settings in the manifest.

A `crop` object adds a second figure after the full run, using `plain/STEM_crop.csv`:
`xmin`/`xmax` trim the time range, `correct: true` subtracts the entry's baseline, and
`exclude: "3.24-3.46"` cuts out a region (multiple ranges are comma-separated). Requests
outside the crop or in a cut-out range are dropped from the cropped figure's analysis,
labels and tables. The full figure keeps all requests. `crop.title` names the second
figure; its default is the entry's title plus " (cropped)". `full: false` keeps only the
crop and requires `crop`. For example:

```json
{"file": "gc/run.RAW", "title": "Group 1",
 "compounds": "2.84=Methanol,3.02=Ethanol", "solvent": "3.30=Acetone",
 "crop": {"xmin": 2.6, "xmax": 9.6, "correct": true, "exclude": "3.24-3.46"}}
```

Each figure's triangulation and integration tables are in `integrate/STEM.txt` (full run)
and `integrate/STEM_crop.txt` (crop), exactly as `irspec gc integrate` prints for that
figure's plain CSV and analysis settings with `--landscape`. `known` fills the Known/Error
columns with the reference percentages you supply. Cropped tables use the retained requests
and baseline `none` after correction. A re-run keeps `integrate/` in place and regenerates
the tables; `session --json` lists their paths.

`session --preview`, `preview FILE.RAW --json` and `--ascii` show the trace and its labels;
`edit … set ymax=900000` and `unset ymax` edit limits, and `edit … peak` the
[requested peaks](#editing-the-manifest-irspec-edit). `set` and `unset` also take `solvent`, `compounds`,
`baseline`, `known`, `min_prominence` and `window`. `irspec plot` draws GC figures with matplotlib or R,
the crop's gap included.

### QUANT-IR gas-phase files

These carry an absorptivity (absorbance per µmol/mol per metre), not an
absorbance, and the file does not say what concentration or path length it was
measured at. irspec will not invent one. Say what to scale the strongest band to,
and say so in your caption:

```json
{"file": "jdx/1634-04-4-IR.jdx", "name": "MTBE_GAS", "peak_a": 1}
```

`"cl": <c×L in µmol/mol·m>` is the alternative when you know the product.

## Calibration curves

Put a Shimadzu quantitation file such as `run.vqud` in a session folder or its `uv/`
subfolder, then run `irspec session DIR`. It exports the instrument tables, the fit CSV
and the plotting CSVs to `csv/calibration/`. In a report that loads `irspec.sty` and builds
from `DIR`, include the figure with `\input{calibration_run.tex}`. A folder containing
only quantitation runs produces the snippets directly. A mixed session also builds its
ordinary spectrum or chromatogram report according to `--build`.

The `"calibration"` entry in `manifest.json` starts with `"model": "file"` (the
instrument's stored K1 and K0) and `"equation": true`. Edit those keys, add
`"weights": "1/y^2"` for a weighted fit, or set the caption in `title`, then rerun.
Each figure uses one standards block, the last by default. Set `block` to pick an
earlier one and choose a fitted model if that block has no stored coefficients.

For a standalone fit, use an `irspec vqud` standard summary or full CSV, or a plain
two-column CSV with headings for concentration and absorbance. For example:

```sh
irspec calibrate run_standard_summary.csv --unknowns run_sample_summary.csv
irspec calibrate standards.csv --model ols --x Concentration --y Absorbance
```

| Model | What it uses |
|---|---|
| `file` | Stored K1 and K0 from the companion `_calibration.csv` (default). Use `--calibration` to supply another path. |
| `ols` | Ordinary least squares with an intercept. |
| `zero` | Least squares through the origin. |
| `wls` | Weighted least squares. Supply `--weights` as `1/y`, `1/y^2`, `1/x` or `1/x^2`. A zero in the weight's denominator gives an error. |
| `poly` | Polynomial least squares. Set `--degree` (default 2) or `degree` in the manifest. |

`irspec calibrate --help` lists all options. The command writes `_fit.csv`, `_points.csv`
and, when given unknowns with readings, `_unknowns.csv`. It prints a ready-to-paste
`\irspeccalibration` call and the calculated concentrations. For a polynomial, the
calculation requires exactly one root in the standards' range.
Python computes the fit. LaTeX draws the supplied coefficients, the equation and R²
when available, and guides for any solved unknowns. The [TeX reference](docs/tex.md#calibration-figures)
lists keys for labels, replicate error bars and equation placement.

## Names

An instrument spectrum keeps its file's stem: `SPA/RUN3.SPA` gives
`csv/RUN3.csv` and `plain/RUN3_plain.csv`. A reference spectrum (`jdx/`, `img/`)
gets a name in capitals with underscores and no spaces, `csv/NAME.csv` and
`plain/NAME.csv` (no `_plain`; the difference is deliberate). The name comes from,
in this order:

1. `"name"` in its manifest entry;
2. `cas_names.json` in the session folder, looked up by the CAS number the file
   name starts with: `{"67-56-1": "METHANOL_GAS", "103-90-2": "ACETAMINOPHEN"}`;
3. the file's own stem (a WebBook file is called after its CAS number, so this
   is rarely what you want).

## CSV files

Two files per spectrum, because the two jobs want different things:

| | archival `csv/` | plain `plain/` |
|---|---|---|
| separator | semicolon | comma |
| decimal mark | comma | point |
| order | descending wavenumber | ascending |
| range | everything the file has | 650 cm⁻¹ and up |
| y | as decoded, never converted | %T, the figures' axis |
| use | keeping the data as it came | plotting, peak picking, correlation, other programs |

The plain CSV has a header line and two columns, wavenumber and intensity; a
spreadsheet, R, matplotlib or pgfplots reads it as it is. The archival form is
the shape Spectragryph exports.

## Optional IR processing

Use `irspec process` on a plain CSV or an OMNIC `.SPA` file. For example, if the
trace is flat from 2700 to 2500 cm⁻¹, subtract its median absorbance there and
inspect the fit with Matplotlib.

```
irspec process plain/sample.csv --baseline offset --flat-windows 2700-2500 --plot --json
```

This writes `sample_processed.csv`, a JSON record and a captioned SVG beside the
input. Choose `--out DIR` for a separate trial. The original stays untouched.
All corrections are optional and run in absorbance. Values above 100 %T remain
visible. See the [processing guide](docs/process.md) for anchor and AsLS fits,
despiking, smoothing and the warnings about new minima and about a correction that
changes the depth of an existing band (`--depth-warn`, default 0.02 absorbance; `0` turns it off).

## The manifest

`manifest.json` is the one place a session is configured. It is a list with one
entry per spectrum, in figure order, written by the first run and kept on every
re-run: your edits stay, new files are appended, vanished files are dropped.

```json
[
  {
    "file": "SPA/PHENACETIN_CRUDE_LR1-2.SPA",
    "title": "Phenacetin (crude)",
    "peaks": [[740.5, 52.3], [1241.9, 47.3], [3253.3, 75.3]],
    "ymin": -5
  }
]
```

| Key | Meaning |
|---|---|
| `file` | path of the spectrum, relative to the folder (`SPA/…`, `jdx/…`, `img/…`) |
| `title` | the caption under the figure, free text (`"Alcohol (stock)"` is fine). A new entry starts with the file's stem (an instrument spectrum), or with its compound name (`"METHYL_CINNAMATE_GAS"` gives "Methyl cinnamate gas"), or with the title inside the `.jdx`; change it here |
| `peaks` | `[wavenumber, label_y]` pairs, as picked; edit, add or delete here (or with `irspec edit … peak`). A bare number is snapped to the nearest local band. `[]` means no peaks. Delete the key to pick again |
| `axis` | y-axis label (default `Transmittance %`) |
| `ymin` | bottom of the y axis; the tool's suggestion is kept as it is, and may be negative for a strong band |
| `ymax` | top of the y axis, default the data's own maximum |
| `xmin`, `xmax` | crop the x axis (cm⁻¹; `xmax` is the left edge), default 650 and 4000; the top of the y axis fits the part that is left unless `ymax` is set |
| `count` | automatic picking keeps this many peaks, the most prominent ones |
| `threshold`, `prominence`, `distance` | peak-picking sensitivity overrides, for a band at the plot edge or noise taken for bands |
| `name` | the reference name above (written back by the first run); one filename component, with no path separators or drive prefix, including names in `cas_names.json` |
| `peak_a`, `cl` | QUANT-IR files only, see above |
| `check` | pictures only: the peak table printed under the SDBS plot, typed as `"3490:84,2977:6,…"`, for the digitiser's own cross-check |
| `args` | pictures only: extra flags for `irspec digitize convert`, as a list. For a book figure: `["--palleros", "--x-ticks", "3500,3000,2500,2000,1500,1000", "--y-ends", "72.7:24.5"]`, with `check` set to the band positions printed under the troughs (`"3027.1,2948.8,..."`); those printed positions then become the peak labels, not the peak finder's |

Every key, its type, the optional `kind`, `figures.json` and the output of every `--json` command are listed in
[`docs/schema.md`](docs/schema.md), for scripts and agents.

## Editing the manifest: `irspec edit`

`irspec edit` changes `manifest.json` from the command line, so a script (or an AI agent)
can do what you do in a text editor. It touches the manifest only (`remove` also moves one
file); run `irspec session` on the folder afterwards to redraw (a re-run keeps what you set), or
add `--build` and `edit` does that for you.

```
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 set title="Phenacetin (crude)" ymin=-5
irspec edit my_lab_folder/ SPA/PHENACETIN_CRUDE_LR1-2.SPA unset ymin
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 peak add 1720 3000    # snapped to the nearest band
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 peak remove 3253
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 peak move 1656.6 --to 1655   # exactly there, not snapped
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 peak clear            # no peaks at all
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 peak auto             # pick again, drop hand edits
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 peak auto --threshold 8   # ...with this setting, which is stored
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 peak auto --count 18  # ...the 18 most prominent ones
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 set process.baseline=asls # correct the trace in the figure
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 move --to 1           # first figure in the report
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 move --to last
irspec edit my_lab_folder/ 62-44-2-IR remove                            # out of the manifest, file to removed/
irspec edit my_lab_folder/ PHENACETIN_CRUDE_LR1-2 set ymin=-5 --build auto   # ...and redraw the report
irspec edit my_lab_folder/ show                 # every entry, as text
irspec edit my_lab_folder/ show PHENACETIN_CRUDE_LR1-2 --json
```

- **Which entry.** `FILE` is the entry's `file` value (`SPA/X.SPA`), or just its file name or
  stem when only one entry has it; an ambiguous or unknown name is an error that lists the
  candidates.
- **Redrawing.** `--build auto|pdfmd|latex|none` runs `irspec session` on the folder after the
  edit (same meaning as for `session --build`; `none` rewrites the markdown and `figures.json`
  without a PDF), and `--md-name` and `--pdfmd` are passed on. Without `--build` nothing is
  redrawn, as before. An edit that changes nothing still rebuilds. If the rebuild fails the edit
  stays written, the reason is on stderr and the exit status is 3. With `--json` the one object
  gets a `"build"` key: `{"mode": ..., "ok": true}`, or `"ok": false` with an `"error"`; the
  session's progress lines go to stderr. `show` takes no `--build`.
- **Which keys.** `set` and `unset` take `title`, `axis`, `name` (text) and `ymin`, `ymax`,
  `xmin`, `xmax`, `threshold`, `prominence`, `distance`, `count` (numbers, stored as JSON numbers; a
  value that is not a number is refused). For IR they also take the parts of `process`, the
  corrections made before the peaks are picked and the figure is drawn (`process.baseline=asls`,
  `process.smooth=9`; [all of them](docs/process.md#put-the-correction-in-the-figure)). Any other
  key is an error naming the allowed ones.
  `xmin`/`xmax` crop the x axis and `ymax` is the top of the y axis, in the TeX figure, in `irspec plot`
  and in `irspec preview`; `set` refuses a lower limit that is not below its upper one, the default
  4000 or 650 when only one x limit is set (exit 2).
- **Peaks.** `peak add X ...` snaps each wavenumber to the nearest local band of that
  spectrum (within 15 cm⁻¹) and adds it with the label height `session` gives a band named by
  its wavenumber alone. `peak remove X ...` takes out the stored peak nearest X, if one is
  within 15 cm⁻¹. `peak move X --to Y` puts that same peak at Y exactly, without looking for a band
  there; its label keeps its distance from the trace. `peak clear` leaves the figure with no peaks
  (`"peaks": []`). `peak auto` picks again with the entry's `threshold`, `prominence`, `distance` and
  `count` (`--threshold N`, `--prominence N`, `--distance N` and `--count N` store them first, and
  `default` instead of a number takes one out). `count` keeps the N most prominent of the bands the
  other three let through. It **replaces everything
  stored, hand edits included**, and lists what it dropped. Each writes an explicit `peaks`
  list, which `irspec session` keeps, so the redraw shows exactly these peaks. They start from
  what the figure shows now (an entry with no `peaks` yet starts from the automatic list), a
  peak already there or none near an X to remove changes nothing (a note goes to stderr, exit
  0), and the changes print as `peak: old -> new` (`--json`: `{"key": "peak", "old": null,
  "new": [1732.7, 93.6]}` for an added peak, the other way round for a removed one). The
  spectrum is read as `session` reads it (an own `.SPA` from the file, a reference spectrum
  from `plain/NAME.csv`, or from the `.jdx` before the first session); with no spectrum to read, exit 2.
- **UV-Vis peaks.** `peak add 275.5` adds that exact wavelength in nm, without snapping.
  The label is the interpolated trace height plus 6% of the visible data's y span, rounded to
  four decimals. `remove X` removes the nearest pick within 5 nm; `move X --to Y` puts it at Y, its
  label at the same distance from the trace; `clear` stores `peaks: []`;
  `auto` deletes `peaks`, so the next session restores the file's stored picks.
- **GC peaks.** `peak add 2.84=Methanol` (or `peak add 2.84`) adds a request to `compounds`. For a time
  that is there already it sets the name, and `peak add 2.84=` takes the name off. A name cannot have a
  comma. The first request ends automatic picking, so list every peak that is to keep its label:
  `peak add 2.84=Methanol 3.02 5.30`. There is no `move`, because a label always stands at its peak's top.
  `remove X` removes the nearest request within `window` (default 0.08 min).
  `clear` and `auto` remove `compounds`, restoring automatic picking. `solvent` stays as it is.
  Added and removed requests print `peak` change records with `[time, name]` values;
  clearing or restoring automatic picks reports the removed manifest key.
- **Order and removal.** `move --to POSITION` puts the entry at that place in `manifest.json`
  (1 is first, `last` is allowed, a number past the end means last, below 1 is exit 2) and
  keeps the order of all the others; the figures in the report follow the manifest order. An
  entry already there is left alone (`--json`: `{"file": ..., "changes": [{"key": "position",
  "old": 3, "new": 1}]}`, with `changes` empty when nothing moved). `remove` takes the entry out
  of `manifest.json` **and moves its spectrum file to `removed/`** (same name; the folder is
  created). Nothing is deleted: put the file back to restore it. The move is needed because a
  file left in `SPA/`, `jdx/` or `img/` is listed again by the next `irspec session`, while
  `removed/` is not looked at, nor filed into `other/`. The `csv/` and `plain/` files made for
  it stay where they are. If `removed/NAME` already exists, nothing is changed and the exit
  status is 2 (a file is never overwritten). The entry's own `peaks`, title and other keys are
  kept nowhere else; `--json` prints the whole entry (`{"file", "removed": {...}, "moved_to":
  "removed/NAME"}`) so you can paste it back. Run `irspec session` afterwards to redraw.
- **What it writes.** The file is replaced atomically (a temporary file in the same folder,
  then a rename). Entries and keys keep their order, a new key goes last, and the file keeps
  its layout (the one `session` writes, else its own indentation, line endings and final
  newline). A command that changes nothing does not touch the file, so running it twice leaves
  identical bytes; `unset` of a key that is not there is not an error.
- **What it prints.** Each change as `key: old -> new`. With `--json`, exactly one object on
  stdout, `{"kind": "ir", "file": "SPA/X.SPA", "changes": [{"key": "ymin", "old": -5, "new": -7}]}` (`old` is
  `null` for a key that was not there, `new` is `null` after `unset`; unchanged keys are not
  listed). `show --json` prints the entry as an object, or all entries as a list.
- **Exit status.** 0 done; 2 the command cannot be carried out (unknown key, not a number, no
  such entry); 1 `manifest.json` is missing or unreadable. Errors go to stderr. It never asks
  anything.

## Looking at a spectrum in the terminal: `irspec preview`

`irspec preview FILE` prints one spectrum as plain text, so you can see what the pipeline is
going to do with it before anything is filed or built. `FILE` is a `.SPA`, a `.jdx` or a CSV.
It reads the file and writes nothing.

```
irspec preview own-29.09/SPA/PHENACETIN_CRUDE_LR1-2.SPA
irspec preview X.jdx --width 100 --height 24
irspec preview X.jdx --ascii            # . : * | instead of Braille dots
irspec preview X.jdx --json             # the numbers only, one object
```

```
PHENACETIN_CRUDE_LR1-2.SPA  --  Transmittance % against wavenumber (cm-1)

    |*********:........:***::**:::::::**|:   .:  . ..
 90 |          ** *****            Q    ||..|||:||||||.*
    |           V  UTSR                 |N||**||*|**|||
 50 |                                   P *KIG*BA*75||1
    |                                   O MJHFD 986 43
 20 |                                     L  EC      2
    |
-10 |
    ++------+-------+------+-------+------+-------+-----
     4,000        3,000  2,500   2,000  1,500        650

axis:    Transmittance %
points:  3734 (3474 between 650 and 4000 cm-1)
peaks:   31 (picked automatically); wavenumber/label height
  1 740.5/52.3   2 784.9/47.3   3 825.4/39.4
  ...
```

- **The plot.** The wavenumber axis runs 4000 to 650 from left to right, as in the figures,
  with intensity up; the trace is the part of the spectrum the figure shows, and the vertical
  extent is the figure's (the same `ymin`, so the room the peak labels need is there too). Each
  picked peak has a symbol (`1`-`9`, then `A`-`Z`, then `a`-`z`) under its band, or above it for an
  absorbance spectrum, and the list under the plot gives its wavenumber and label height. A peak
  with no free place near the curve is listed with `-` and is not marked.
- **Characters.** Braille dots (2 x 4 per character) when stdout's encoding is UTF-8, else, or
  with `--ascii`, `.` (low in its cell), `:` (middle), `*` (high) and `|` (a steep stretch).
  Everything around the trace is ASCII either way.
- **Width and height.** The terminal's width when stdout is a terminal, 80 columns when it is a
  pipe or a log (the text is otherwise the same); `--width N` and `--height N` (rows of plot,
  default 20) override both.
- **What is shown is what a session would do.** The peaks, the label heights and the `ymin` come
  from the code `irspec session` runs, and a `.jdx` is converted as the session converts it
  (fractional %T times 100, an absorbance to %T, which the text says). If the file is listed in a
  `manifest.json` in its folder or the folder above, that entry is used (its `peaks`,
  `threshold`, `prominence`, `distance`, `axis`, `ymin`, and `peak_a` or `cl` for a QUANT-IR
  file), so `irspec edit` followed by `irspec preview` shows the edit. Otherwise the peaks are the
  automatic ones.
- **`--json`** prints exactly one object and no plot: `file`, `kind` (`ir`, the plot kind), `format` (`spa`, `jdx`, `csv`: the file's),
  `axis`, `converted_from` (`"Absorbance"` or `null`), `points`, `range` (`x` and `y`, of
  the figure's window for `y`), `ymin`, `peaks` (`[wavenumber, label_y]` pairs) and
  `peaks_from` (`"automatic"` or `"manifest.json"`).
- **Exit status.** 0 done; 2 when the file cannot be read or drawn (a missing file, a file that
  is not what its name says, a QUANT-IR file with no `peak_a` or `cl` to scale it, a width below
  30 or a height below 3); the reason is on stderr. It never asks anything.
- **The limit.** The preview shows the shape, the ranges, the peak positions and which peaks are
  marked. It does not show fonts, the exact place of the labels in the figure, or its tick
  spacing. Several spectra at once (`--stack`) is not there yet.

### Preview a whole folder before filing

```
irspec session DIR --preview [--width N] [--height N] [--ascii] [--json] [--title STEM=TITLE]
```

A dry run that shows more than `--dry-run`: it prints the planned file moves exactly as
`--dry-run` does, then, for every spectrum in `DIR` (loose, or already in `SPA/` and `jdx/`), the
same text `irspec preview` prints, headed by the place and the names the file will get (`title`,
`csv/...`, `plain/...`, as `irspec session` would give them). **It writes nothing**: no folder,
no `manifest.json`, `figures.json`, `.md`, `.tex` or `.pdf`, and no file is moved. A loose file
is read from where it lies.

- An existing `manifest.json` is respected as `irspec preview` does (its peaks and titles win),
  and `--title STEM=TITLE` is honoured in the header. `--dry-run` together with `--preview` means
  the same as `--preview`; `--build`, `--formats` and `--dpi` are ignored.
- Pictures (`img/`) are listed with the names they will get and a note that `irspec session`
  digitizes them; they are not drawn here.
- `--json` prints exactly one object and nothing else on stdout:
  `{"moves": [{"from", "to"}, ...], "spectra": [...], "images": [...]}`. Each spectrum is what
  `irspec preview --json` prints for it (with `file` relative to `DIR`, where the file is now) plus
  `will_be_filed_as` (e.g. `"SPA/RUN3.SPA"`), `title`, `csv` and `plain`; a spectrum that could not
  be read has `file`, those four keys and `error`.
- **Exit status.** 0 done; 1 when one or more spectra could not be read (each is listed with its
  error and the others are still shown); 2 when `DIR` is not a folder, has no spectra, its
  `manifest.json` cannot be used, or `--width`/`--height` are too small. The reason is on stderr.

## In a window: `irspec gui`

```
irspec gui my_lab_folder/
```

This opens the folder in your browser, or use the app [for the Mac](gui/mac/README.md) or [for Windows](gui/win/README.md), which shows the same
page in a window of its own and is built from this repository with one command. The spectra stand on the left, sorted by kind. The chosen one
is in the middle, and its title, range, corrections and peaks are on the right. It draws IR, UV-Vis
and GC. A picture shows once `irspec session` has read it, and a calibration is listed without a plot.

- **Zoom and move.** Drag a box over the part you want to see, and it fills the plot. A flat box, or
  one begun over the numbers of an axis, changes that axis only. Pinch on a trackpad to zoom, or
  scroll with Ctrl (Cmd on a Mac) held. Scrolling with two fingers moves, as does dragging with Shift.
  `+` and `−` zoom around the chosen peak, or the middle. A right click (two fingers on a trackpad) or
  Backspace goes back one zoom. **Show all**, or `0`, shows the whole spectrum again.
- **Peaks.** Click a band to label it. Click a label to choose it: the arrow keys then move it
  (with Shift faster), and Delete removes it. For IR, **How many** keeps the most prominent ones, or none, **Pick
  again** starts over, and **Picker settings** has the limits for what counts as a peak.
  For UV-Vis, **As in the file** brings back the peaks that the instrument stored. In a GC trace a chosen
  peak has a field for its **Name**; the first change by hand asks for all the peaks that are labelled
  then, and **Automatic** goes back to picking them.
- **Clean up (IR).** Take a baseline away, smooth, or remove spikes, as [`process`](docs/process.md) does.
  **Flat** takes away one level, measured where nothing absorbs. **Points** draws a smooth curve through
  points that you place in the plot. **Auto** follows the background by itself, and its **Stiffness** says
  how closely. The plot changes while a slider moves, and letting go saves. The original stays visible in
  grey unless you turn it off. A yellow note says in plain words what to check, and **Turn off** takes
  every correction out again.
- **Title and range.** Type them on the right, or drag the red handles on the axes. A number also
  changes when you drag it up or down, or click it and scroll or press ↑ ↓. Or zoom to the part you want
  and press **Use zoom**. **Reset** goes back to the automatic range and shows all of it.
- **Undo and redo.** With the arrows at the top or Ctrl/Cmd+Z, for as long as `irspec gui` runs. They end
  when another program changes `manifest.json`, so that its change is not lost.
- **Add files.** Drop them anywhere on the page. They are copied into the folder, never over another file.
- **Every change is saved at once** in `manifest.json`, and the line under the plot shows the
  [`irspec edit`](#editing-the-manifest-irspec-edit) command that does the same. In a folder that has no
  `manifest.json` yet, the first change sorts the loose files into `SPA/`, `jdx/` and so on. The page
  asks before it does. Undo puts them back, and so does `irspec session DIR --unsort` at any later time.
  The spectra themselves are never changed.
- **Figure.** This tab shows the figure as it will be exported, drawn by TeX, Python (matplotlib) or R,
  whichever is installed; without any of them there is no such tab. Click the page to enlarge it. A change on the right draws it again; while TeX
  is at work, Python's version stands in. The zoom of the plot does not count here, the range does.
- **Compare.** Up to six spectra of one kind in one plot, each in its own colour. Click them on the left
  to add or remove them; one of another kind begins a new comparison. **Together** puts them on one axis,
  **One above another** gives each its own. Beside each name is its value under the pointer, and for IR `r`,
  how alike it is to the first one (1 is the same, as [`irspec corr`](#the-other-commands) says).
  It is only for looking and for Export: `manifest.json` stays as it is.
- **Export.** Writes this spectrum, or all of them, into the folder and lists the files. Drawn by **Window**,
  it is the plot as you see it in Edit, zoom included, as PNG or SVG in light colours, and nothing else has
  to be installed. **Copy picture** puts it on the clipboard, ready to paste into a report. TeX, Python and
  R are offered where they are installed and also write PDF and TIFF. A comparison is drawn by Window or TeX. With TeX, **The TeX for your own
  document** has the call to paste into a report.
  The commands are [`irspec plot --only`](#drawing-without-tex-matplotlib-and-r) and `irspec session`.
- **It stays on your computer.** No other computer can reach the page, and its address carries a key that
  is new each time. Close it with Ctrl-C in the terminal.

| Option | Meaning |
|---|---|
| `--no-browser` | print the address and open nothing |
| `--check-every SECONDS` | how often the page looks for changes on disk (default 1; 0 for never) |
| `--max-file-size MB` | the largest file that can be dropped on the page (default 200) |

The labels are placed for the screen, so they can stand elsewhere than in the figure.

## Pictures: PNG, TIFF, SVG

`--formats` takes a comma-separated list. The pictures are made **from the figure
PDF**, one file per spectrum into `figures/`, so they all look like the PDF.

| Format | File | Made by | Notes |
|---|---|---|---|
| `png` | `NAME.png` | poppler | `--dpi` (default 300) |
| `tiff` | `NAME.tiff` | poppler | LZW-compressed, the same pixels as the PNG |
| `svg` | `NAME.svg` | poppler (`pdftocairo`) | looks exactly like the PDF anywhere; text is drawn as outlines, so it **cannot be edited as text** |
| `svg-text` | `NAME_text.svg` | MuPDF (`mutool`) | labels stay real `<text>` for Inkscape or Illustrator; the fonts' names are kept, so **STIX Two must be installed** where it is opened; TeX's word gaps are not space characters, so a label reads "Transmittance%" in an editor while it draws correctly |

A PDF you already have can be converted without a session:
`irspec export fig.pdf --formats png,tiff --dpi 600 --out pics/ --names A,B,C`
(`--names` gives the file stems in page order; without it the pages are called
`page-1`, `page-2`, …; the default folder is `figures/` beside the PDF).

## Drawing without TeX: matplotlib and R

`irspec session` also writes `figures.json`: the figures (the plain CSV, title,
y-axis label, peaks, `ymin`) in a form that knows nothing about OMNIC, JCAMP or
TeX. Two more drawing programs read it, and neither needs TeX:

```
irspec plot my_lab_folder/                                  # matplotlib: PNG
irspec plot my_lab_folder/ --formats png,svg-text,pdf       # more formats
irspec plot my_lab_folder/ --backend r --formats png,svg    # R and ggplot2
Rscript irspec.R my_lab_folder/ --formats png               # R, without Python
```

(`irspec plot --print-r-script` prints where `irspec.R` is; the script stands
alone, so a class that works in R needs only that file and a `figures.json`.)
Pictures go to `figures/matplotlib/` or `figures/r/`, so they never overwrite
the ones made from the TeX PDF.

One spectrum on its own needs no session run before, and nothing else in the
folder is written:

```
irspec plot my_lab_folder/ --only X.SPA --formats pdf,svg         # matplotlib (or --backend r)
irspec plot my_lab_folder/ --only X.SPA --backend tex             # its page as a PDF, by TeX
irspec plot my_lab_folder/ --only X.SPA --backend tex --formats png,source
irspec plot my_lab_folder/ --only X.SPA --tex-call                # the TeX for your own document
```

It is drawn as `irspec session` would draw it, from its file and
`manifest.json`.

Two to six spectra of one kind in one figure, on one axis or one above another (this needs TeX):

```
irspec plot my_lab_folder/ --compare X.SPA Y.jdx
irspec plot my_lab_folder/ --compare X.SPA Y.jdx --layout stacked --no-labels --formats pdf,svg
```

Each is drawn as in its own figure, and the first is the red one. `--tex-call` prints the TeX here too.

`--backend tex` writes into `figures/` and also knows
`source`: the folder `X_source/` with the `.tex`, the `.md` and everything they
read, to build, change or hand on. (That one needs no TeX.)
Options: `--formats`, `--out`, `--size
WIDTHxHEIGHT` in inches (default 10x6.6), `--dpi` (300), `--no-caption`.

| | matplotlib | R |
|---|---|---|
| needs | `matplotlib` | R with `ggplot2`, `jsonlite` (`ragg` for PNG/TIFF and `svglite` for SVG are used when installed) |
| formats | png, tiff, pdf, svg (text as outlines), svg-text (editable text) | the same five; pdf and svg need an R with working cairo (on macOS, CRAN's R has it only with XQuartz: `brew install --cask xquartz`), the others do not |
| font | STIX Two Text if installed, else the bundled copy; the one used is printed | the same (the R script looks for the bundled copy in the `fonts/` folder beside it, so keep that folder with it) |

All three drawings (TeX, matplotlib, R) share one set of numbers
(`src/irspec/layout.py`), measured on the TeX figure: the axis box, the x axis
from 4000 to 650 cm⁻¹, the trace (0.5 pt, `#B03A2E`), the peak labels (8 pt,
rotated, hanging below their `label_y` on a short grey leader tick) and where
the y axis starts and stops. They differ in the y tick spacing (pgfplots' rule
is its own), in antialiasing, and in where the caption sits, so *the same
figure*, not the same pixels. The TeX version remains the reference.

UV-Vis and GC figures are drawn the same way, with their
labels standing above the band as nulabreport's `\labplot[kind=uvvis]` and
`\chromatogram` place them: the x value as the peak list gives it (GC: two
decimals), the compound's name on the line above it, a grey leader from just
above the peak up to the label, nothing clipped but the trace. Their x axis is
the scan's or the run's own ends, GC's y ticks read `600 000` (a thin space
between thousands), and the rows a GC crop excludes are a gap in the trace.
The x tick spacing can differ from pgfplots' (LR4's 2.6–9.6 min crop: 0.5 min
here, 0.2 in TeX).

## How the PDF is made

`--build auto` (the default) uses **pdfmd** when available and **plain LuaLaTeX**
otherwise. Choose `--build pdfmd` to build from Markdown or `--build latex` to
build from the generated TeX. Both build modes keep an existing local
`irspec.sty` and copy the bundled style beside the source if it is absent.
Delete the local file to refresh it from the bundle on the next build.
If you build Markdown from `irspec spa batch` or
`irspec gc batch` yourself, make the style available with `irspec tex link`.

### Use `irspec.sty` in a LaTeX document

Run `irspec tex link` to make `\usepackage{irspec}` available through your TeX
user tree. If TeX already finds the same or a newer version outside `TEXMFHOME`,
the command skips creating a link. Run `irspec tex link --status` from your
document's directory to see which style file TeX finds. If an existing managed
link shadows a newer copy, both commands report it. Use
`irspec tex link --unlink` to remove the link and stop shadowing the newer copy.

To build the CTAN TDS archive from a checkout, run
`python3 scripts/build_ctan.py "$TMPDIR/irspec-ctan"`. The versioned zip contains
the style, the [short manual and installation notes](ctan/), and the text of the
LPPL, the style's licence.
The builder uses LuaLaTeX when available, otherwise pdfLaTeX.

The default trace colour is `irspecred` (`#B03A2E`). To draw a trace in
gold (`#E0B154`), pass `trace color=irspecgold`. Existing documents can
still use `nuirred` and `nugold`. The package supplies these as aliases when
the names are free and respects existing colour definitions.

Use `[none]` to place a plot at the call site with ordinary page breaking.
For numbered captions this uses the caption skip and removes the extra
vertical spacing from the plot's centered block.

`\irspecbeforefloat` runs before plots requested with `[H]` and full-width
gels are placed in the text flow. LaTeX's page builder places `[t]` floats,
so spacing at the call site does not set the space above the float.

#### Caption look

Numbered plot captions use the document's font family. The default `report`
look uses centred footnote-size italics and a period after the figure number.
The `plain` look uses centred normal-size upright type and a colon.
Choose one of these forms after `\usepackage{irspec}`.

```latex
\irspecsetup{caption look=report}
\irspecsetup{caption look=plain}
\irspecsetup{caption size=small,caption shape=up,caption label separator=space,caption justification=raggedright}
```

`captionskip` sets both skips and defaults to `0.3\baselineskip`. For separate
skips, use `caption above skip=10pt,caption below skip=0pt`. The raw
`caption style` options apply last, so `caption style={belowskip=0pt}`
overrides the lower skip. You can also give these keys as package options.
See the [full TeX caption key reference](docs/tex.md).

`\irspectrumstack` and `\irspectrumcompare` choose how to arrange their panels with `layout`
(`auto`, `stack`, `side`, `grid`). On a report page `auto` stacks them under one x axis, as
before; on a wide frame (a landscape page, a slide) two or three panels stand side by side and
four form a 2 x 2 grid. `\irspecsetup{layout=stack}` turns the automatic choice off. See the
[panel layout reference](docs/tex.md#panel-layout-of-stacks-and-comparisons).

## The other commands

`session` is what most people want; the others are its steps, for when one step is
all you need. Each has its own `--help`.

| Command | Does | Example |
|---|---|---|
| `irspec session DIR` | the whole thing above | `irspec session own-29.09/ --formats png` |
| `irspec export PDF` | PNG/TIFF/SVG from a PDF | `irspec export fig.pdf --formats svg` |
| `irspec edit DIR` | set or unset a manifest key, edit peaks, reorder or remove an entry, show the entries ([above](#editing-the-manifest-irspec-edit)) | `irspec edit own-29.09/ X set ymin=-5` |
| `irspec process FILE...` | [despike, correct a baseline or smooth IR spectra](docs/process.md) | `irspec process X.csv --baseline offset --json` |
| `irspec preview FILE` | one spectrum as text in the terminal, with its peaks ([above](#looking-at-a-spectrum-in-the-terminal-irspec-preview)) | `irspec preview own-29.09/SPA/X.SPA --ascii` |
| `irspec gui DIR` | the folder's spectra in a window of the browser ([above](#in-a-window-irspec-gui)) | `irspec gui own-29.09/` |
| `irspec plot DIR` | the figures drawn by matplotlib or R, no TeX; with `--only FILE` one spectrum, also by TeX | `irspec plot own-29.09/ --backend r --formats png` |
| `irspec spa` | `.SPA` → CSVs and peaks; `batch` for several, `plot` for a legacy matplotlib PNG/SVG | `irspec spa convert run.SPA` |
| `irspec jdx` | `.jdx` → CSVs, one file or a folder | `irspec jdx convert X.jdx --name X --out csv/X.csv --plain-out plain/X.csv` |
| `irspec peaks` | peak-pick a `.SPA`, `.jdx` or CSV (`--json` for a script) | `irspec peaks plain/X.csv` |
| `irspec digitize` | a picture → CSVs, with a redraw check | `irspec digitize convert img/X.gif --name X --out csv/X.csv --plain-out plain/X.csv` |
| `irspec palleros` | extract pages and crop figures from a Palleros PDF | `irspec palleros page Palleros.pdf 22 --out-dir pages` |
| `irspec a2t` | Absorbance → %T (`--to absorbance` for the other way) | `irspec a2t plain/X.csv --out plain/X_T.csv` |
| `irspec absorptivity` | QUANT-IR absorptivity → Absorbance | `irspec absorptivity X.jdx --name X --out csv/X.csv --plain-out plain/X.csv --peak-a 1` |
| `irspec corr` | Pearson r between spectra (the first is the reference) | `irspec corr plain/REF.csv plain/UNKNOWN.csv` |
| `irspec vspd` | a Shimadzu UV-Vis `.vspd` → `wavelength,absorbance` CSV; `info`, `peaks` (the picks stored in the file, as a `\labplot[kind=uvvis]` peak list), `verify` against the instrument's text export | `irspec vspd convert scan.vspd --out scan.csv` |
| `irspec vqud` | a Shimadzu quantitation file (`.vqud`) → CSVs of the standards, the unknowns and the calibration (refitted, and compared with the fit the file stores); `info` reads a `.vqud`, `.vqut` or `.vqum` without writing | `irspec vqud run.vqud out/run` |
| `irspec calibrate` | evaluate an instrument calibration or fit standards, calculate unknown concentrations and print a TeX figure call | `irspec calibrate run_standard_summary.csv` |
| `irspec spectrum` | digitize MS and NMR spectrum pictures into CSVs, peak tables and TeX calls | `irspec spectrum ms PIC.png --x-ticks 10:10 --y-ticks 0:20 --out trace.csv` |
| `irspec tlc` | turn TLC plate images or PDF pages into black-line contour PNGs | `irspec tlc plate.png --out contour.png` |
| `irspec gel` | measure synthetic or photographed gels, calibrate band masses and write labelled figures | `irspec gel all gel.json` |
| `irspec scan` | straighten and clean page photos into PNGs and size-budgeted JPEGs | `irspec scan page.png clean.png clean.jpg --flatten` |
| `irspec gc` | Thermo Xcalibur `.RAW` (GC) → archival and plain CSVs; `info`, `crop` with baseline correction and excluded ranges, `integrate` peak areas and report tables, `verify`, `batch` Markdown | `irspec gc convert run.RAW --out csv/run` |

`irspec corr` compares only requested grid points measured in both spectra
(default grid: 700–3900 cm⁻¹, step 1 cm⁻¹; set `--lo`, `--hi`, `--step`). If
coverage restricts the comparison, a NOTE on stderr gives the actual range.
With fewer than two shared grid points, the command exits with status 2,
naming both measured ranges and printing no correlations.

For `irspec digitize convert --palleros`, prepare the book figure with
[`irspec palleros`](#extracting-book-figures-with-irspec-palleros). For OMNIC
screenshots, `--omnic` reads the tick labels with tesseract.
The module docstrings are the long documentation of each tool: what was checked,
and how.

### Extracting book figures with `irspec palleros`

Use your own PDF copy of *Experimental Organic Chemistry*. The book and its pages
are excluded from the irspec distribution.

- `irspec palleros page PDF PAGE ...` extracts whole pages as black-on-white
  1-bit PNGs. Use the PDF's page numbers.
- `irspec palleros auto PDF PAGE ...` proposes crop boxes from the caption text
  and saves an annotated preview for checking the boxes.
- `irspec palleros crop PAGE.png NAME x0,y0,x1,y1` saves `Palleros_NAME.png`.
  Coordinates refer to the page after any `--rotate` adjustment.
- `irspec palleros build MANIFEST.tsv` rebuilds crops from a manifest of page
  numbers and boxes. See `irspec palleros --help` for the manifest format.

## Can I trust the output?

The tools began as the IR scripts of the author's lab-report package and were
moved here without changing what they compute. The tests
(`PYTHONPATH=src python3 -m unittest discover -s tests`) hold that in place:

- the CSV pair for the author's own phenacetin spectrum is compared byte for byte
  with the ones the original scripts made;
- sixteen commands are compared with recorded exit codes, console output and
  file hashes. The Markdown hashes include the switch to `irspec.sty` in 0.4.2;
- the Markdown from `session` and `ir_organize` is compared byte for byte,
  and the generated TeX is compiled with the bundled style;
- every exported file is compared with `pdftoppm` of its own PDF page;
- the y limits of the drawing code are held to what the TeX figure really draws
  (frame and tick positions read from the PDF on six y ranges); the matplotlib
  figure's line data, limits, label texts and positions are compared with the
  CSV and the peak list; the R script's limits and ticks are compared with the
  Python ones; the UV-Vis and GC labels of the matplotlib PDF and the R SVG
  (baseline, line spacing, leader) are measured as the TeX figure's were and
  held to them;
- calibration fits are checked against numerical references. LaTeX tests measure the
  frame, annotations, replicate bars and unknown guides, and compile a session snippet
  after changing the model and equation settings in the manifest.

Three more checks run on the author's own coursework folders (the environment
variable `IRSPEC_LR6_IR` points at them) and are skipped everywhere else; they
are how the WebBook and SDBS paths were shown to give byte-identical CSVs.

`irspec spectrum`, `irspec tlc`, `irspec gel`, `irspec scan`, `irspec vspd`, `irspec vqud` and `irspec gc` were moved from the same package.
Their output on the test files is compared with what the original scripts wrote. The
instrument readers were also checked on the author's original instrument files, byte for
byte; the picture tools are checked on deterministic synthetic drawings.

The sample files in `tests/data/` are the author's own measurements: one IR
spectrum, one UV-Vis spectrum and two UV-Vis quantitation files, the last three
anonymised ([`tests/data/README.md`](tests/data/README.md) says how). No other
student's data and no instructor's material is in this repository.

## Versioning

`0.MINOR.PATCH` until 1.0, then [Semantic Versioning](https://semver.org).

- **Minor** (`0.2.x` → `0.3.0`): opens a new line: for something that could break
  a folder or a script someone already has (a command-line flag renamed or
  removed, a manifest key or the folder layout changed, the CSV or figure format
  changed, a `--json` key renamed or removed), or for a new line of work the
  author opens (0.3: gas chromatography).
- **Patch** (`0.2.0` → `0.2.1`): everything else inside a line, new features
  included. Each change that lands gets its own patch version and its own
  `CHANGELOG.md` entry, so nothing waits unreleased. Only the newest version at
  each push is tagged and uploaded to PyPI, so a version in between may exist only
  in the changelog.
- **No version** for a commit that changes documentation only (the README, `docs/`,
  gallery images, the CTAN manual's prose): no bump, no `CHANGELOG.md` entry and no
  lettered entry. It reaches PyPI with the next release. This is the same rule as in
  nulabreport.
- **`SPEC_VERSION`** (in `irspec/figure.py`, now 1) is a separate integer, written
  into figure descriptions. It changes only when the manifest/figure format breaks,
  and it is frozen at 1.0.
- **0.1.0** was the first release: the TeX pipeline, the exports and the matplotlib
  and R backends. **0.2.0** added the command-line foundation: `irspec edit`,
  `irspec preview`, `--json` and [`docs/schema.md`](docs/schema.md). **0.3.0** opened
  the GC line with `irspec gc`, breaking nothing of 0.2. **0.8.0** opened the window,
  `irspec gui`. **1.0.0** is
  planned for when the formats have settled.
- The version lives in one place, `irspec.__version__`. A release is a git tag
  `vX.Y.Z` plus an entry in `CHANGELOG.md`.

Anything that depends on irspec before 1.0 should pin the minor version
(`irspec>=0.2,<0.3`).

## Roadmap

- **Editing from the command line** is available through `irspec edit` with
  `set`, `unset`, `show`, `peak`, `move`, `remove` and `--build`. Use `set name=` to rename.
  Scripts can read [JSON output](docs/schema.md) from `session`, `peaks`, `preview`,
  `edit` and `process` with `--json`.
- **A preview in the terminal** (`irspec preview FILE` and `irspec session --preview` are in; still
  to come: `--stack`): the spectrum drawn in text to the width of the terminal, with what the run
  is going to do;
- **`\irspectrum` reading `.SPA` and `.jdx` files directly** in LuaTeX, with automatic peaks
  and the x and y ranges chosen in the call, so a report needs no CSV;
- [**Optional IR processing**](docs/process.md) is available in the 0.7 series.
  `irspec process` supports despiking, baseline correction and smoothing, and the manifest's `process`
  key puts the result in the figure. Band areas remain open.
- **1.0** when the command line, the manifest and the figure format have settled;
- **A window** (`irspec gui`) shows, edits, compares and exports a folder's spectra in the browser. The apps for
  the Mac and for Windows are in [`gui/mac`](gui/mac/README.md) and [`gui/win`](gui/win/README.md).

What is open is listed in [`TODO.md`](TODO.md); the reasons and the design are in [`docs/design/`](docs/design/).

UV-Vis and GC session figures and calibration snippets are in. Coming, one kind at a time
([`docs/design/plot-kinds.md`](docs/design/plot-kinds.md)): MS and NMR spectra digitized from pictures, TLC plates. Out of scope:
identifying compounds, and anything that extracts figures from copyrighted books.

## Development

```
PYTHONPATH=src python3 -m unittest discover -s tests
```

The original scripts the code came from are in the git history (tag `legacy-oracle`, folder
`legacy/`; see `PROVENANCE.md`); the tests compare against what they produced, recorded
in `tests/data/`. Edit the standalone style in `tex/irspec.sty` and keep
the wheel's copy in `src/irspec/data/` byte-identical.

### Releasing

The version bump and the `CHANGELOG.md` entry go in one commit on `main`; then the tag:
`git tag -a vX.Y.Z -m "irspec X.Y.Z" && git push origin vX.Y.Z`. The tag starts
`.github/workflows/publish.yml`, which refuses a tag that is not `irspec.__version__`,
runs the tests, builds, and uploads to PyPI by trusted publishing (no token is stored; the
PyPI project lists this repository, `publish.yml` and the environment `pypi`).

## Licence

irspec has two licences, by role. `tex/irspec.sty` (and its identical copy in
`src/irspec/data/`) and the CTAN bundle's manual and readme (`ctan/`) are under the LaTeX
Project Public License 1.3c or later (`LICENSE-LPPL-1.3c.txt`: you may use, copy and
modify them, and a modified copy distributed under the same name must be renamed or clearly
marked as changed). The Python program and everything else are MIT (`LICENSE`). It bundles three unmodified fonts from the STIX
Fonts Project (STIX Two Text Regular and Italic, STIX Two Math; about 1.9 MB), which
are under the SIL Open Font License 1.1, not MIT: the notice and the license text
are in `src/irspec/data/fonts/` (`OFL.txt`, `README.txt`) and travel with every copy,
as the license asks. They are used only when STIX Two is not installed.
