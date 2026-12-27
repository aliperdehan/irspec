# irspec: the files and the `--json` output

This is the description a script, an AI agent or a GUI reads instead of guessing. The README
explains each command for a person; this file lists keys. `tests/test_json.py` fails when a key
that irspec writes or prints is missing here.

Two numbers version it:

- **`SPEC_VERSION`** (`figure.py`, now 1): the on-disk files, `manifest.json` and `figures.json`.
  It changes only when one of them breaks, not when an optional key is added.
- **The `--json` objects** follow the package version. From 0.2.0 a key is added, never renamed
  or removed, within a minor line (0.2.x); a reader ignores keys it does not know. A rename or a
  removal opens the next minor version and is listed in `CHANGELOG.md`.

## Conventions

- **`kind` is the plot kind**: `"ir"` (a spectrum of wavenumber against %T or absorbance),
  `"uvvis"` (absorbance against wavelength, `uv/`) or `"gc"` (signal against time, `gc/`). More are
  planned ([plot-kinds.md](design/plot-kinds.md)). Every `--json` object says it
  (`kind` on the object, and on each spectrum inside it), so a reader never has to assume. In a
  trace entry (`manifest.json` or `figures.json`) `kind` is optional and **absent means
  `"ir"`**; irspec writes it there only for a kind other than `ir` (`src/irspec/kinds.py`; a
  kind owns folders, and `session` fills in the kind of a file in another kind's folder, and
  refuses an entry whose stated kind does not own its folder). A reader that finds a value it does not know must refuse rather than
  draw it as IR: `Figure.from_entry`, `session`, `preview` and `edit peak` do (`edit set`, `unset`,
  `move` and `remove` work on any entry, and their `--json` `kind` is the entry's as stored).
  Session manifests also support `"calibration"` for quantitation data.
- **`format` is the file's own format**: `"spa"`, `"jdx"`, `"csv"`, `"vspd"`, `"raw"` (and, for a
  picture, the extension). Not to be confused with `kind`.
- **Paths** use `/`. Session paths are relative to the session folder, except for
  the absolute top-level `folder`. On a loose file, `peaks` and `preview` report
  `file` as supplied. [Processing paths](#irspec-process) can be absolute or
  relative to the working directory.
- **Standard output** carries exactly one JSON object (or, for `edit show` without a FILE, one
  list) and nothing else. Progress lines, notes and errors go to standard error.
- **Errors.** A command that cannot do what was asked prints the reason on stderr and exits
  non-zero, printing no object. The one exception is a build that fails after the work was done
  (`session`, `edit --build`): the object is printed with `"build": {"ok": false, "error": ...}`
  and the exit status is non-zero (`session`: 1; `edit`: 3).
- **Peaks** are `[x, label_y]` pairs (for IR, the wavenumber in cm⁻¹), `label_y` in the y units
  of the figure: one decimal for IR, four for a kind whose labels stand above the band. Always
  this shape, under the key `peaks`; such a kind's apex heights are a separate list, `apex`.
- Text (`title`, `axis`) is plain, never LaTeX-escaped.

## `manifest.json`

A JSON list, one object per input, in figure order. The first `session` run writes it; every
later run keeps it. All keys except `file` are optional.

| Key | Type | Meaning |
|---|---|---|
| `file` | string | input path relative to the folder, e.g. `SPA/…`, `jdx/…`, `img/…`, `uv/…` or `gc/…` |
| `title` | string | the caption under the figure |
| `peaks` | list of `[wavenumber, label_y]` | the labelled bands; `[]` is none, an absent key means "pick them" |
| `axis` | string | y-axis label, default `Transmittance %` |
| `ymin` | number | bottom of the y axis |
| `ymax` | number | top of the y axis (the frame goes a hair above); default the data's own maximum |
| `xmin`, `xmax` | number | crop the x axis, in cm⁻¹ (`xmax` is the left edge); default 650 and 4000. `set` refuses a lower limit that is not below its upper (an x limit alone: its default), and `session` stops on one |
| `threshold` | number | peak picking: % of the dynamic range (default 5) |
| `prominence` | number | peak picking: scipy prominence in y units (default 3) |
| `distance` | number | peak picking: least gap between peaks in cm⁻¹ (default 8) |
| `count` | integer | peak picking (IR): keep this many, the most prominent of those the three keys above let through (default: all) |
| `name` | string | the output name (references and collision-qualified instrument names are written back); a single filename component, with no path separators or drive prefix |
| `peak_a`, `cl` | number | QUANT-IR files only: the scale (never invented) |
| `check` | string | pictures only: the printed peak table, `"3490:84,2977:6"` |
| `args` | list of string | pictures only: extra flags for `irspec digitize convert` |
| `kind` | string | the plot kind; absent means `"ir"` |
| `process` | object | IR only: the corrections `session` makes before it picks peaks and draws ([below](#the-process-key)); absent, or without a step, means none |

### The `process` key

Corrections run in absorbance on the plain trace (650 cm⁻¹ and up), always in the order of this table.
Every part is optional. `irspec edit` stores each step with all its settings, defaults included.

| Key | Type | Meaning |
|---|---|---|
| `despike` | object | `window` (odd, in first differences, default 5) and `threshold` (median absolute deviations, default 8) |
| `baseline` | object | `method`: `"offset"` with `flat_windows` (pairs in cm⁻¹, default `[[3900, 3700], [2700, 2500], [1850, 1800]]`), `"anchors"` with `anchors` (two or more wavenumbers), or `"asls"` with `lam` (default 1e6) and `p` (default 0.01) |
| `smooth` | object | `window` (odd number of samples, required) and `order` of the polynomial (default 3) |
| `depth_warn` | number | the `IR_BAND_DEPTH_CHANGE` threshold in absorbance units (default 0.02, 0 for never) |

An unknown key or a setting of another method stops the session.

GC entries (`gc/*.RAW`, any case) use `compounds` instead of `peaks` (a `peaks` key is
refused). No analysis results are written back to the manifest. All keys below are optional;
`title`, `axis`, `ymin`, `ymax`, `xmin`, `xmax` and `name` retain their meanings above,
with time in minutes and signal in counts. `axis` overrides the detector's y label.

| Key | Type | Meaning |
|---|---|---|
| `compounds` | string | requested peaks, `"2.84=Methanol,3.02=Ethanol"`; absent: automatic picking |
| `solvent` | string | requested solvent peaks, `"3.30=Acetone"` |
| `baseline` | string | `"auto"` (default), `"flat[:min]"`, `"none"`, or comma-separated anchor times |
| `min_prominence` | number | minimum prominence in noise-sigma units, default 20 |
| `window` | number | request matching window, default 0.08 min |
| `known` | string | known percentages for tables, `"Methanol=6.67,..."` |
| `crop` | object | `xmin`, `xmax` (minutes), `correct` (bool, default false), `exclude` (comma-separated time ranges), `title` (string); adds a second figure; requests outside the crop or inside exclusions are dropped |
| `full` | boolean | default true; false keeps only the crop and requires `crop` |

Quantitation inputs (`uv/*.vqud`, any case) carry `kind: "calibration"`. The `title`
is the caption. The generated figure is a TeX snippet for a report to input.

| Key | Type | Meaning |
|---|---|---|
| `model` | string | `"file"` (stored coefficients, default), `"ols"`, `"zero"`, `"wls"`, or `"poly"` |
| `weights` | string | required for `"wls"`: `"1/y"`, `"1/y^2"`, `"1/x"`, or `"1/x^2"` |
| `equation` | boolean | show the equation and available R² (default true) |
| `block` | string or integer | standards block to fit (default last) |
| `degree` | integer | positive degree for `"poly"` (default 2) |

## `figures.json`

What `session` writes beside the manifest, after the run: the list of trace figures every
drawing backend reads.
A list of objects, in figure order.

| Key | Type | Meaning |
|---|---|---|
| `spec` | integer | `SPEC_VERSION` |
| `csv` | string | the plain CSV to plot, relative to `figures.json`; `plain/NAME_corrected.csv` for an entry with `process` |
| `title` | string | caption; for an entry with `process` it ends with a sentence naming the corrections |
| `axis` | string | y-axis label |
| `peaks` | list of `[wavenumber, label_y]` | as above |
| `ymin`, `ymax`, `xmin`, `xmax` | number | present when set, as in the manifest |
| `width`, `height` | string | TeX lengths; mean nothing outside TeX; present when not the default |
| `kind` | string | optional; absent means `"ir"` |
| `apex` | list of number | a kind whose labels stand above the band: the trace's height at each peak, same order as `peaks`; absent for IR |
| `names` | list of string | GC only: peak names, same order as `peaks` and clamped `apex` |
| `corrected` | boolean | true when `csv` is the corrected trace of an entry with `process`; absent otherwise. Pictures drop the `_corrected` of the CSV's name |
| `leader` | number | IR only: the length of a label's leader in y units, default 3; present when a tight y range made the labels hang again, `peaks` then has the new heights and only the bands inside the frame |
| `restrict_y` | boolean | GC only: data exceed `ymax`; TeX clamps with `restrict y to domain*` |

GC writes `ymax` from its analysis, the detector's `axis` label (baseline-corrected for a
corrected crop), and both figures when an entry has `crop`. These additions keep spec 1.

## `irspec session DIR --json`

A real run, `--dry-run`, or (with `--preview`) the preview below. The progress lines go to stderr.

| Key | Type | Meaning |
|---|---|---|
| `kind` | string | the one kind of the folder's inputs (e.g. `"ir"` or `"calibration"`), or `"mixed"` |
| `folder` | string | the folder, absolute |
| `dry_run` | boolean | true under `--dry-run`: then only `kind`, `folder`, `dry_run` and `moves` exist |
| `moves` | list of objects with `from` and `to` | loose files filed into `SPA/`, `jdx/`, … (made, or planned) |
| `spectra` | list | one per figure, in order (below) |
| `outputs` | object | what was written (below) |
| `build` | object | `mode` and `ok` and, when `ok` is false, `error`; `mode` is the resolved one: `pdfmd`, `latex` or `none` |

A `spectra` item:

| Key | Type | Meaning |
|---|---|---|
| `file` | string | the manifest `file` |
| `kind` | string | `"ir"` |
| `title`, `name`, `axis` | string | caption, the name the CSVs carry, y-axis label |
| `peaks` | list of `[wavenumber, label_y]` | as drawn |
| `n_peaks` | integer | how many |
| `ymin` | number or null | |
| `csv`, `plain` | string | the archival and the plain CSV, both raw |
| `corrected` | string | only with a `process` correction: the corrected CSV, which the figure reads |
| `process` | object | only with a correction: `operations`, `prominence_tolerance`, `new_minima`, `max_depth_change`, `depth_warn`, `raw_max`, `corrected_max` and `warnings`, as in [`irspec process`](#irspec-process). `warnings` can also hold `IR_STORED_PEAKS`: the entry's stored peaks are not the ones automatic picking finds on the corrected trace |
| `integrate` | string | GC only: this figure's triangulation and integration tables, relative to the session folder |

`outputs`: `manifest` and `figures` (strings), `markdown`, `tex` and `pdf` (string, or null
when not made), `pictures` (list of strings, from `--formats`). GC sessions also include
`integrate` (a list of relative table paths, one per GC figure, in figure order). Sessions
with `.vqud` inputs include `calibrations` (a list of relative TeX snippet paths in manifest
order). With only calibration inputs, `build.mode` is `"none"`.

## `irspec session DIR --setup --json`

`kind`, `folder` and `moves` as in a `session` object, `manifest` (string, `manifest.json`) and `files` (list of
strings, the `file` of every entry, in order). With `--dry-run` it is the `--dry-run` object: nothing is moved.

## `irspec session DIR --unsort --json`

`folder` and `moves` as in a `session` object, the other way round (`from` is in the subfolder), and `kept`: a list of
objects with `file` and `reason`, the files that stay where they are. With `--dry-run` nothing is moved.

`.irspec-sorted.json` in the folder is what it goes by: `moves`, a list of `{from, to}` relative to the folder, and
`folders`, the subfolders that the sorting made. Every run that sorts files writes it before the first one moves.

## `irspec session DIR --preview --json`

Writes nothing. `{kind, moves, spectra, images}`: `kind` as in a real run; `moves` as above; `spectra` one object per `.SPA` or
`.jdx`, each the `irspec preview` object (below) plus `will_be_filed_as`, `title`, `csv`, `plain`
(or `error`, with the exit status 1, for one that could not be read); `images` one object per
picture (`file`, `kind`, `name`, `csv`, `plain`, `note`): pictures are digitized by a real run,
not drawn here.

With quantitation inputs, `calibrations` lists the planned `uv/…` input paths. A full run
exports and fits their standards.

## `irspec preview FILE --json`

| Key | Type | Meaning |
|---|---|---|
| `file` | string | as given |
| `kind` | string | `"ir"` |
| `format` | string | `spa`, `jdx`, `csv`, `vspd` or `raw` |
| `axis` | string | what the figure's y axis is called |
| `converted_from` | string or null | `"Absorbance"` when it was converted to %T |
| `points` | integer | points in the file |
| `process` | object | only with a correction: as in a `session` spectrum; the peaks, range and frame are then the corrected trace's |
| `trace` | object | only with `--points`: `x`, `raw` and `corrected`, lists of equal length. For IR they are what the plain CSVs hold (650 cm⁻¹ and up, %T). `corrected` is null without a correction; a sample without a number is null |
| `range` | object with `x` and `y` | each `[min, max]`; `y` is the figure's window |
| `ymin` | number or null | |
| `xlim`, `ylim` | `[left, right]`, `[bottom, top]` | the frame the figure would have: the crop or 4000 to 650, and the y axis with its padding |
| `peaks` | list of `[wavenumber, label_y]` | |
| `names` | list of string | GC only: peak names, same order as `peaks`; empty for a peak without one |
| `peaks_from` | string | `"automatic"` or `"manifest.json"` |

## `irspec peaks FILE --json`

Instead of the review table. A `.SPA` input still writes its two CSVs, as it does without
`--json`; they are listed in `written`.

| Key | Type | Meaning |
|---|---|---|
| `kind`, `file`, `format`, `axis` | | as in `preview` |
| `mode` | string | `auto` or `manual` |
| `peaks` | list of `[wavenumber, label_y]` | the figure's pairs |
| `bands` | list of number | the intensity at each peak, same order, kept apart so `peaks` has one shape |
| `peaklist` | string | the `x/label_y,…` argument of `\irspectrum` |
| `ymin_suggestion` | integer or null | %T spectra with peaks |
| `ymax_suggestion` | integer or null | absorbance spectra with peaks |
| `settings` | object | `threshold`, `prominence`, `distance`, `gap`, `collision_cm`, `step` |
| `written` | list of string | CSVs written (a `.SPA` input only) |

## `irspec edit DIR FILE … --json`

For `set`, `unset`, `peak` and `move`: an object with `kind`, `file` and `changes`, where `changes`
is a list of objects with `key`, `old` and `new` (`old` null for a key that was not there, `new` null after `unset`; a peak has
`key` `"peak"` and the pair as `old`/`new` (UV-Vis: `[wavelength, label_y]`; GC requests:
`[time, name]`, with an empty name for a bare time). UV-Vis `auto` removes `peaks`; GC
`clear`/`auto` remove `compounds`, reported as key removal records. A change of `process` gives one record per
part (`process.baseline`, …; the step's whole object as `old`/`new`) and one `peak` record per label height worked out
again, with both `old` and `new`; `notes`, a list of sentences, is there when the stored peaks differ from what
automatic picking finds now. `move` has key `"position"`). `remove` gives
`kind`, `file`, `removed` and `moved_to`, `removed` being the whole manifest entry that was taken out
and `moved_to` `"removed/NAME"` or null. With `--build` the object gains `build`, with `mode` and `ok`
(and `error`); a failed rebuild exits 3 with the object still printed.

`irspec edit DIR show [FILE] --json` prints the entry as stored (an object), or all entries as a
list; the entries are the manifest's, with no key added.

## `irspec process`

`--json` prints one object with `kind` equal to `"ir"` and a `spectra` list in input
order. Each record also lives in its own `NAME_processed.json`, beside the processed
CSV. This command leaves the session's `manifest.json` alone; the manifest's own
corrections are its [`process` key](#the-process-key).

| Key | Meaning |
|---|---|
| `kind`, `file`, `axis` | `"ir"`, input path and input/output units (`"Transmittance %"` or `"Absorbance"`) |
| `sha256`, `version` | SHA-256 of the input bytes in hexadecimal and the irspec version |
| `csv`, `manifest` | Output paths. All paths here use forward slashes and are absolute or relative to the working directory as supplied. |
| `operations` | Ordered list of corrections. Empty for an unchanged copy. |
| `prominence_tolerance` | With corrections, the larger of 0.0001 absorbance units and 1% of the strongest raw band prominence |
| `new_minima` | Count of processed %T minima above that tolerance without a matching raw minimum within two samples |
| `max_depth_change` | Largest absolute change in band prominence in absorbance. An unmatched band has depth zero on the missing side. |
| `depth_warn` | The threshold used for `IR_BAND_DEPTH_CHANGE`, in absorbance units (`--depth-warn`, default 0.02; 0 means the warning was off). Present also in the record of an unchanged copy. |
| `raw_max`, `corrected_max` | Highest %T of the input and of the output, for either axis (an absorbance file's lowest absorbance is its highest %T). Equal for an unchanged copy. |
| `warnings` | List of objects with `id` and `text`. `IR_WINDOW_BAND` identifies a flat window containing a raw band above tolerance; its object also has `window` (the two ends). `IR_NEW_MINIMA` reports new minima. `IR_BAND_DEPTH_CHANGE` says the correction changed the depth of an existing band by more than `depth_warn`; its object also has `threshold` (the same number) and `bands`, a list with one object per band beyond it, largest change first: `wavenumber` (cm⁻¹), `raw_depth` and `processed_depth` (prominence in absorbance, 0 for a band that is gone) and `change` (processed minus raw; negative is shallower). `IR_WORSE_OVERSHOOT` says the corrected %T maximum is higher than the raw one and above 100 %T; its text gives both maxima. |

A baseline entry has `operation` equal to `"baseline"`, `method`, `params` and the
measured `baseline_min` and `baseline_max` in absorbance. For `anchors`, `params.anchors`
lists wavenumbers in ascending order. For `asls`, `params` holds `lam` and `p`. For
`offset`, `params.flat_windows` lists endpoint pairs in cm⁻¹ and the entry's `offset`
is the median absorbance of the samples in their union.

When selected, `despike` comes before the baseline and `smooth` comes last.
The `despike` entry gives `params.window` in first differences, `params.threshold`
in median absolute deviations and `count` for the samples replaced. The `smooth`
entry gives `params.window` in samples and `params.order` for the polynomial.
The guard compares the final trace with the original. It pairs as many minima as
possible within two samples, using each minimum once. Among equally large sets of
pairs it chooses the one with the smallest total shift in samples.

With `--plot`, `plot` is the path to the SVG and `caption` is the note drawn below
it. The figure shows the same samples in %T, including values above 100.

## `irspec gui DIR --for-app`

One object on one line, as soon as the page can be opened: `url` (string, with the key), `folder` (string, the folder's full path)
and `version` (string, irspec's).
