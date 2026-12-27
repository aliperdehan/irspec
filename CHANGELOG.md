# Changelog

irspec follows the rules in the README's "Versioning" section. Newest first.

## v0.8.15 — 2026-12-27

Pre-edit state: commit `883e6bf6`.

- `irspec.sty` names the same version as irspec again. In 0.8.14 it still said 0.8.13;
  nothing else in it was different.

## v0.8.14 — 2026-12-27

Pre-edit state: commit `96fc7f37`.

- **An app for Windows**, in `gui/win/`: the page of `irspec gui` in a window of its own
  for each folder, with menus, recent folders, and folders or spectra dropped on it.
  Exported files open in their own program. It runs the irspec that your terminal runs.
  Build it with `dotnet build -c Release`. It is not part of the Python package.
- On Windows, the Figure tab of `irspec gui` works when the spectra are on another drive
  than the temporary folder. Before, it said "path is on mount 'C:', start on mount 'D:'"
  and showed no figure.
- On Windows, a figure or an export that is stopped takes the TeX or R it started with
  it. Before, that went on by itself.
- On Windows, irspec no longer keeps a `.vspd` or `.vqud` file open after reading it, so
  the file can be moved or deleted at once.

## v0.8.13a — 2026-12-27

Pre-edit state: commit `aa1324b4`.

- Tests only: two tests of the window's export relied on an installed TeX and failed on
  GitHub, where there is none. They now say themselves which program is there.

## v0.8.13 — 2026-12-27

Pre-edit state: commit `f6092242`.

- **An app for the Mac**, in `gui/mac/`: the page of `irspec gui` in a window of its own
  for each folder, with menus, Open Recent, folders dropped on its icon, and Open With for
  `.spa`, `.jdx` and `.vspd` files. Exported files open in their own program. It runs the
  irspec that your terminal runs. Build it with `gui/mac/build.sh --install`; Apple's
  Command Line Tools are enough. It is not part of the Python package.
- `irspec gui DIR --for-app` is for such programs: it opens no browser, says in one line
  of JSON where the page is, and ends when its standard input is closed.

## v0.8.12 — 2026-12-27

Pre-edit state: commit `19d4e1f4`.

- **Peaks of UV-Vis and GC in `irspec gui`.** Click a band to label it, click a label to
  choose it, Delete to remove it, as for IR. The arrow keys move a UV-Vis peak, and **As
  in the file** brings back the ones the instrument stored. A chosen GC peak has a field
  for its **Name**. The first change by hand in a chromatogram keeps all the labels that
  are shown, and **Automatic** goes back to picking them. **Picker settings** has the
  least height and the window for GC.
- `irspec edit … peak move X --to Y` works for UV-Vis. For GC it is still refused, because
  a label stands at the top of its peak.
- `irspec edit … peak add 2.84=NAME` names a GC peak that is requested already, and
  `2.84=` takes the name off. Before, both changed nothing.
- `irspec edit … set` and `unset` take the GC keys `compounds`, `solvent`, `baseline`,
  `known`, `min_prominence` and `window`.
- A GC name with a comma is refused with the reason. Before, `1,2-dichlorobenzene` was
  stored, and then the chromatogram could be neither drawn nor edited.
- The peaks of a UV-Vis file can be edited before the first `irspec session`; it stopped
  with "no spectrum" until now.
- In the window, a limit of five characters such as −0.06 is no longer cut off.

## v0.8.11 — 2026-12-27

Pre-edit state: commit `43b45125`.

- **Compare**, a new tab of `irspec gui`: two to six spectra of one kind in one plot, each
  in its own colour. Click them on the left to add or remove them. **Together** puts them
  on one axis, **One above another** gives each its own. The panel shows the value of each
  under the pointer, and for IR how alike it is to the first (the `r` of `irspec corr`).
  Zooming works as in Edit, and Export writes the comparison as PNG, SVG or, with TeX, as
  PDF and TeX source. Nothing of it is saved in `manifest.json`.
- `irspec plot DIR --compare FILE FILE ...` draws the same figure by TeX, with
  `--layout stacked` for one above another, `--no-labels`, `--formats`, `--out`, `--dpi`
  and `--tex-call`.
- TeX: the new key `stack sep` sets the space between stacked panels (8pt, as before), and
  `irspecblue`, `irspecgreen`, `irspecviolet`, `irspecamber` and `irspecpink` are the colours after
  `irspecred`.
- The tabs are always there now; without TeX, matplotlib or R only **Figure** is missing.
- Fixed: a picture exported or copied from the window could lose its colours and lines when the
  fonts took a moment to load.

## v0.8.10 — 2026-12-27

Pre-edit state: commit `4930587f`.

- A figure with a tighter y range keeps its peak labels. Their heights are made for the whole
  axis, so in a part of it the staggered ones fell out of the frame. When a label does not fit,
  they are now hung again for that figure, each as near its band as it can without touching
  another, in TeX, matplotlib and R. A label placed by hand stays while it fits, a band outside
  the frame has none, `manifest.json` keeps the old heights, and a figure whose labels fit is
  unchanged. `figures.json` then has the key `leader`, and the TeX call `trough tick`.
- TeX: the label under a deep band is no longer cut off in a low figure. `\irspectrum` and its
  stacks and overlays move the bottom of the axis down just far enough, unless `ymin` or
  `enlarge y limits` is given. The new key `trough tick` sets the length of the leader (3).
- Fixed: with a cropped x axis and no `ymax`, matplotlib, R, `irspec preview` and the window drew
  an IR figure's y axis up to the highest point of the whole spectrum, TeX up to the highest one
  in the crop. All do as TeX does now.

## v0.8.9 — 2026-12-27

Pre-edit state: commit `e7ab3983`.

- **Use zoom**, beside Reset under Range, makes the part of the spectrum in view the range of the
  figure, so a crop can be drawn with the mouse. It is an ordinary change of `xmin`, `xmax`, `ymin`
  and `ymax`: Undo and Reset take it back. An axis that was not zoomed stays automatic.
- The plot no longer shrinks a little when the command under it needs a second line.

## v0.8.8 — 2026-12-27

Pre-edit state: commit `5dbf89e4`.

- The window saves its own plot, so an export needs neither TeX nor matplotlib nor R: in
  **Export**, drawn by **Window**, as PNG at any resolution or as SVG, into `figures/window/`. It
  is what Edit shows, without the handles and in light colours. A zoomed part gets its range in
  the name, so it does not replace the whole. **Copy picture** puts it on the clipboard.
- TeX, Python and R are offered only where they are installed. With none of them the tab Figure
  is left out.
- Going away from a figure and straight back no longer shows "irspec plot failed (exit -15)".
- Closing the Terminal window ends `irspec gui` as Ctrl-C does: a figure still being drawn is
  stopped and the temporary files are removed.

## v0.8.7 — 2026-12-27

Pre-edit state: commit `0df27638`.

- The window has the tab **Figure**: the figure as it will be exported, drawn by TeX, Python
  (matplotlib) or R, whichever is installed. A change in the panel draws it again. TeX takes some
  seconds, so Python's drawing stands in until it is ready. Nothing is written into the folder.
- **Export** writes the figure of one spectrum (`irspec plot DIR --only FILE`) or those of the
  whole folder (`irspec session DIR`, and `irspec plot DIR` without TeX) as PDF, PNG, TIFF, SVG,
  SVG with editable text, or TeX source. It shows the command, the folder, the files it wrote,
  and the TeX for a document of your own. It can be stopped.
- Undo goes on after an export of the whole folder, although that saves `manifest.json` too.
- The top bar follows the sketch: the tabs, Undo and Redo, and Export above the panel. The
  corners have three sizes instead of a dozen: what is pressed is round, what holds a value is a
  soft box, large surfaces are cards.

## v0.8.6 — 2026-12-27

Pre-edit state: commit `5ccd23df`.

- `irspec plot DIR --only FILE` draws one spectrum as `irspec session` would, straight from its
  file and `manifest.json`. No session has to run before, nothing else in the folder is written,
  and another spectrum that cannot be drawn does not stop it.
- With `--only` there is a backend more, `--backend tex`: the figure's page as PDF, PNG, TIFF or
  SVG in `figures/`, without the page number it has in the whole folder's PDF. Its format
  `source` writes the folder `NAME_source/` with the `.tex`, the `.md` and all they read, and needs
  no TeX.
- `irspec plot DIR --only FILE --tex-call` prints the TeX that draws the figure, for a document of
  your own.

## v0.8.5 — 2026-12-27

Pre-edit state: commit `11732554`.

- In the window, a right click on the plot (two fingers on a trackpad) or Backspace goes back to
  before the last zoom, and in the end to the whole spectrum. A pinch counts as one zoom. With a
  peak chosen, Backspace still removes that peak.
- **Reset** beside Range also takes back the zoom. It used to leave the plot zoomed in, and it was
  not there at all when only the zoom had changed.
- **Show all** is a button that stands out, and the line above the plot says how to go back.
- Fixed: in Edge and Chrome the keys of the plot did nothing after a click on `+`, `−` or
  **Show all**.

## v0.8.4 — 2026-12-27

Pre-edit state: commit `7f362a4f`.

- The window has **Clean up** for IR: a baseline (off, flat, through points, automatic with its
  stiffness), smoothing, removing spikes, and the original in grey. The plot changes while a
  slider moves; letting go saves it as `irspec edit ... set process.…`.
- The points of a baseline are placed in the plot: click to add one, drag to move it, click it to
  remove it.
- The window says the warnings of a correction in plain words, for example "2 new dips came up.
  Check them against the original." The commands keep the exact texts.
- With `--json`, the warning `IR_WINDOW_BAND` also has `window`, the two ends of the interval.

## v0.8.3 — 2026-12-26

Pre-edit state: commit `0f70fda2`.

- `irspec session DIR --unsort` moves the files that a session sorted into `SPA/`, `jdx/`,
  `other/` and so on back to where they lay. `manifest.json` and everything irspec made stay.
  Nothing is written over: a file whose old place is taken stays, and the command says so.
- For that, every run that sorts files first writes what it moves into `.irspec-sorted.json` in
  the folder. Folders sorted by an older version have no such list.
- In the window, sorting the files is a step of its own that Undo takes back. The question names
  the files and says how to put them back later.
- Fixed: in a folder that was not sorted yet, Enter in a field also answered that question with
  "Not now" (since 0.8.2).

## v0.8.2 — 2026-12-26

Pre-edit state: commit `61688371`.

- In the window, dragging over the plot draws a box and zooms to exactly that part. A flat box,
  or one begun over the numbers of an axis, changes that axis only.
- A pinch zooms both axes around the pointer. It did nothing in Safari before. Scrolling now
  moves the view, and so does dragging with Shift; with Ctrl or Cmd held, scrolling zooms.
- `+` and `−` zoom both axes around the chosen peak, or the middle, and keep the trace in view.
- "How many" goes down to 0 (`irspec edit ... peak clear`).
- The numbers of the range and of the picker change when they are dragged up or down, or clicked
  and then scrolled or changed with ↑ ↓. The plot shows a range while it changes.
- The keys of the plot work in Safari after a click on a button.

## v0.8.1 — 2026-12-26

Pre-edit state: commit `33ca4320`.

- `irspec gui` can change things. IR peaks: click a band to label it, choose a label to move it
  with the arrow keys or remove it, keep the N most prominent, pick again, change the picker's
  settings. Every kind: the title, and the range, typed or with handles on the axes. Undo and
  redo. Each change is saved in `manifest.json` at once, and the matching `irspec edit` command
  stands under the plot.
- A change made by another program is never written over: the page shows it and asks for the
  edit again. `irspec edit` itself now refuses to write when `manifest.json` changed while it
  ran.
- The first change in a folder without `manifest.json` sorts the loose files into `SPA/`, `jdx/`
  and so on. The page asks first.
- Files dropped on the page are copied into the folder, never over another file.
  `--max-file-size MB` limits them (default 200).
- `irspec edit ... peak move X --to Y` puts an IR peak at Y exactly, without snapping to a band.
- `irspec edit ... peak auto --count N` keeps the N most prominent peaks. It is stored as
  `count`, which `irspec session` follows too. `default` instead of a number takes `--count`,
  `--threshold`, `--prominence` or `--distance` out again.
- `irspec session DIR --setup` only sorts the files and writes `manifest.json`.
- `irspec edit` reads a `.jdx` spectrum itself when no session has made its `plain/` CSV yet;
  that was an error before.
- In the window a double-click in the plot no longer shows all of it, because a click there now
  adds a peak. **Show all**, `0` or a double-click beside the axes does.

## v0.8.0 — 2026-12-26

Pre-edit state: commit `5f3ca0fc`. The 0.8 series is the window.

- `irspec gui DIR` opens a folder in the browser: its spectra on the left by kind, each with a
  small trace, the chosen one in the middle with zoom and pan, and its title, range, corrections
  and peaks on the right. IR, UV-Vis and GC are drawn; pictures too, once a session has read
  them; calibrations are listed without a plot. Light and dark follow the system. This version
  only shows: it writes nothing, and a folder without `manifest.json` opens as well.
- The page follows changes on disk, such as an `irspec edit` in another terminal.
  `--check-every SECONDS` says how often it looks (default 1, 0 for never), `--no-browser` only
  prints the address.
- The page is served on 127.0.0.1 with a new key each time, and a request from another site or
  without the key is refused. No new dependencies.
- `irspec preview --json` of a GC file has `names`, the peak names in the order of `peaks`.

## v0.7.20 — 2026-12-26

Pre-edit state: commit `550ce601`.

- Fix: a picture of a corrected spectrum was written as `NAME_corrected.png`, so a report that
  links `NAME.png` kept showing the raw trace without an error. `session --formats` and
  `irspec plot` (matplotlib and R) now keep the name `NAME.png`; exporting again replaces the
  old picture. `figures.json` says `corrected: true` for such a figure. The CSV is still
  `plain/NAME_corrected.csv`, and a spectrum whose own name ends in `_corrected` keeps it.

## v0.7.19 — 2026-12-26

Pre-edit state: commit `d22ff063`.

- A corrected trace reaches the figure. An IR entry of `manifest.json` can carry `process`
  (`despike`, `baseline` with `offset`, `anchors` or `asls`, `smooth`, `depth_warn`), and
  `irspec session` applies it before it picks peaks and draws. The corrected trace is a new
  file, `plain/NAME_corrected.csv`; the instrument file, `csv/` and `plain/NAME.csv` stay raw,
  and the caption names the corrections. Without the key every output is unchanged.
- `irspec edit ... set process.baseline=asls process.smooth=9` and `unset process` (or a part
  of it). Stored peaks keep their wavenumbers and their label heights are worked out again on
  the trace as it then is; a note says when automatic picking would find other peaks.
- The session's JSON has the diagnostics and warnings of the correction, under `process` in
  each corrected spectrum.
- `irspec preview` draws the corrected trace, and `--json --points` adds the samples, raw and
  corrected.
- `irspec edit ... peak auto --threshold N --prominence N --distance N` stores the settings and
  picks with them.
- `irspec process` gives the same files as before; its steps moved to `processing.py`, where
  all four commands use them.

## v0.7.18b — 2026-12-24

Pre-edit state: commit `d0a53048`. `tests/test_docs.py` keeps `TODO.md` and `docs/design/`
in step, which replaced `docs/roadmap.md`: every line of the list ends with the heading of
its design, every named heading exists, and every design that says "Not built", "Not
fixed", "Not decided", "Not verified" or "Idea" has a line. Seen to fail on a renamed
heading, a deleted line and a line without a design. Two test comments no longer name the
old file; five comments in `kinds.py` and `uvvis.py` still do and change with the next
code. Nothing that ships changed.

## v0.7.18a — 2026-12-23

Pre-edit state: commit `21873ab7`. Versions are written with a `v` and a dash before the
date in every changelog heading, as in the author's other repositories; the 91 older
headings follow, and only those lines changed. `tests/test_docs.py` looks for the new
form. CLAUDE.md says that the subject of a commit with a version starts with it
(`v0.7.18a: ...`). Nothing that ships changed.

## v0.7.18 — 2026-12-23

Pre-edit state: commit `6178e76`.

- Fix: with the plot cache on, a call carrying a bare `%` or `#` was not left out of it. The
  marker it is compared with was made by `\newcommand`, so it was `\long` and never `\ifx`-equal
  to the key: such a call went into the cache under the key `skip`, which every other such call
  would then share. Found by reading the code while tracing a nulabreport failure; no report
  is known to have hit it.

## v0.7.17 — 2026-12-21

Pre-edit state: commit `aec5095`.

- Fix: `svg-text` made no editable text on the mutool of Ubuntu 24.04 (1.23.10): `irspec export`
  found no file, and once the file was found it held the labels as outlines. `mutool draw` takes
  `-O text=text` only in MuPDF's development branch (its source writes outlines in every release
  to 1.27.0, and `-O` there means spot rendering), and 1.23 names its output `name1.svg` when the
  `-o` name has no `%d`. The call is now `mutool convert -F svg -O text=text`, which reads the
  option in 1.23.10, with the page's file made under `%d` in a scratch folder and moved to its
  name.
- Checked on Ubuntu 24.04 (mutool 1.23.10): `tests/test_export.py` `test_svg_text_keeps_text`
  fails before and passes after. Not checked with another mutool, nor on macOS.

## v0.7.16 — 2026-12-21

Pre-edit state: commit `26d9428`.

- Fix: `\irspectrumpage`, `\labstackpage` and `\chromatogrampage` shipped no page of their own
  on the 2023-11-01 LaTeX kernel (TeX Live 2023, Ubuntu 24.04), which `\NeedsTeXFormat`
  (2022/06/01) allows. The stacked pages hang on the kernel's `build/page/before` and
  `build/page/after` hooks, and that kernel has neither: `\AddToHook` on a hook nothing uses
  never runs, so the panels vanished without an error (one page out where three were
  expected). The style now defines the pair and calls it first and last in `\@outputpage`,
  where a kernel that has the hooks does, only when `\IfHookExistsTF` says they are missing;
  on a newer kernel nothing changes (the branch is not taken, so TeX Live 2026 does not
  exercise it).
- Checked on Ubuntu 24.04 (LuaHBTeX 1.17.0, kernel 2023-11-01): `tests/test_tex_style.py`
  `test_standalone_plot_kinds` (`stackpage`) fails before and passes after (16 of 16 pass);
  nulabreport's `test_saved_page_bare_captions` (three pages expected, one came out) fails
  before and passes after. Found by running nulabreport's unit and smoke tests there; irspec's
  CI installs no TeX, so these tests had only run on a current TeX Live.

## v0.7.15a — 2026-12-14

Pre-edit state: commit `d39e525`.

- Tests only. A band whose depth changes by exactly the threshold does not warn
  (`tests/test_processing.py`; the mutant `>=` fails it). The 0.7.15 mutation check covered the
  vanished-band step only; the boundary was not tested before this entry.

## v0.7.15 — 2026-12-14

Pre-edit state: commit `f4d437c`.

- `irspec process` warns with `IR_BAND_DEPTH_CHANGE` when a correction changes the depth of
  a band the input already had by more than 0.02 absorbance units. `max_depth_change` was in
  the record but nothing was raised: an AsLS fit that made an O-H band shallower
  (0.0693) passed without a word. The threshold is the new option `--depth-warn ABS`
  (default 0.02; `0` turns the warning off; a negative or non-finite value is refused).
  Smaller changes seen on real spectra (0.0135, a lifted broad band; 0.0083, with anchors)
  stay silent by default. A band that the correction removes counts as a change of its whole
  depth; a band that only appears afterwards stays with `IR_NEW_MINIMA`.
- The message and the record say what exceeded it: the record has `depth_warn` (the
  threshold used, also in the record of an unchanged copy) and the warning object has
  `threshold` and `bands` (wavenumber, depth before and after, change; largest first). The
  text shows five bands at most. `max_depth_change` is unchanged. Documented in
  `docs/process.md`, `docs/schema.md` and the README.
- Tests (synthetic spectra only): the threshold is strict, the bands and text are right,
  `--depth-warn 0` is silent and keeps the measurement, 0.005 fires for the two small
  changes, a vanished band counts, a new minimum alone does not, bad values are refused.
  Mutation-checked by dropping the vanished-band step. Not verified: other real spectra.

## v0.7.14a — 2026-12-14

Pre-edit state: commit `d23c0f1`.

- Tests only. `tests/test_ir_layout_pinned.py` pins the trace and axis boxes of six figures on
  a portrait page (stacks of 2 and 4, a comparison, a stack with explicit sizes, two page
  stacks) to what irspec.sty 0.7.11, the style before the `layout` key, drew
  (`tests/data/layout_portrait_expected.json`): a report keeps its layout. The test would have
  caught the stray space of 0.7.13 that moved a page stack by 1.6 pt. The shared test helper
  now copies the style under the name `irspec.sty`, so a mutation check with another style file
  really loads it.

## v0.7.14 — 2026-12-14

- The copy of `irspec.sty` shipped in the wheel was one line behind the source in 0.7.13: it
  lacked a `%` after `\irspec@layout@auto{#1}`, whose end-of-line space moved a page stack
  (`\irspectrumpage`) 1.6 pt to the right. Both copies are the same again.

## v0.7.13 — 2026-12-14

- Make the side and grid layouts of 0.7.12 readable on a 4:3 slide: the panel size is now
  that of the plot rectangle (`scale only axis`), the height no longer depends on the float
  budget (beamer sets `\textfraction` to 0.9, which left 27 pt), and a panel narrower than
  `narrow panel` (6cm) gets `\scriptsize` tick labels and, for the `ir` kind, a tick every
  1000 cm-1, so the labels no longer run together. `panel sep` is 1.5cm.
- `side ratio` is 1.1: a 4:3 beamer frame is 1.14 (a sidebar theme can lower it).
- The five layout keys work in `\irspecsetup` too, setting the default for the document.
- The lower padding of 0.7.11 sits at the x of the first label, so it also works when
  `xmin` and `xmax` zoom to a window that does not hold the lowest sample.

## v0.7.12 — 2026-12-14

- New `layout` key for `\irspectrumstack`, `\irspectrumcompare` and `\labstack`:
  `auto` (the default), `stack`, `side` or `grid`. On a tall frame (a report page)
  `auto` stacks exactly as before. On a wide frame (a slide, a landscape page) it
  puts two or three panels side by side and four in a 2 x 2 grid, because stacked
  panels on a 4:3 slide get about 1.2 cm each. The thresholds are keys (`side ratio`
  1.1, `grid ratio` 0.9 on line width over text height), as are `panel sep` (1.5cm)
  and `panel ratio` (0.65). `width`, `height`, `xsize` and `ysize` still win.
  Overlays and page stacks ignore it. A comparison's own 6.2 cm panel height is now
  the key `stack height`, used only when the panels stack.

## v0.7.11 — 2026-12-14

- Fix a regression of 0.7.5: an absorbance panel with labels and no `ymin` lost its
  lower padding, so the trace sat on the bottom of the frame. A gap of a tenth of the
  data's range is kept below the lowest point (`up pad`, default 0.1; 0 turns it off).
  An explicit `ymin` or `enlarge y limits` still wins.

## v0.7.10 — 2026-12-14

- The pdfmd picture-cache key now includes the version string of the irspec
  style, so a new `irspec.sty` does not reuse figures drawn by an older one (a
  cached absorbance figure kept its old labels after the 0.7.5 fix). Existing
  cached figures are drawn again once.

## v0.7.9 — 2026-12-14

- A one-panel `\irspectrumoverlay` now draws its trace and labels in the call's
  `trace color`, else irspec red, like `\irspectrum`; it was black. The black and red
  palette starts to apply with two panels. An `overlay colors` list in the call
  applies from the first panel as before. The pdfmd picture-cache state records
  whether the call gave that list.

## v0.7.8 — 2026-12-14

- Correct `IR_WORSE_OVERSHOOT` (0.7.6) for absorbance files. It compared the
  highest absorbance, so a flat baseline at -0.05 moved to 0 warned although that is
  the right correction. Both axes are now judged in %T: the warning needs the
  corrected maximum to be above the raw one and above 100 %T. `raw_max` and
  `corrected_max` are the highest %T for either axis (an absorbance file's lowest
  absorbance); the 0.7.6 record gave absorbance values for such files.

## v0.7.7 — 2026-12-14

- `irspec process --anchors 650` on a CSV that starts at 650.858 now says where
  the spectrum runs and which anchors are outside it, instead of only that the
  anchors must lie in the sampled range. The documentation example uses 660.

## v0.7.6 — 2026-12-14

- `irspec process` warns `IR_WORSE_OVERSHOOT` when the corrected maximum is higher
  than the raw one in the input's units (for %T spectra only when it also ends
  above 100 %T). Anchors on a lifted fingerprint region raised one maximum from
  137.1 to 200.2 %T and `IR_NEW_MINIMA` alone did not say so. The message and
  the record (`raw_max`, `corrected_max`) carry both numbers.

## v0.7.5 — 2026-12-14

- Fix the peak labels of an absorbance spectrum in the TeX style. `\irspectrum`,
  `\irspectrumoverlay` and the stacks drew them for %T: a leader as tall as the
  axis and the text on the band. When the y label contains "absorbance" (or with
  `band direction=up`; `band direction=down` keeps the old style), an entry
  `x/y` is the top of the band and the label stands above it on a 6 pt tick
  (`up tick`). The axis keeps room for the labels above its highest data
  (`up room`, default `auto`) unless `ymax` or `enlarge y limits` is given.
- The y ticks of an absorbance axis are plain decimals (0, 0.05, 0.1), not
  `5 . 10^-2` with a scale factor; `scaled y ticks=base 10:n` still wins.
- %T figures and the other kinds are unchanged.

## v0.7.4 — 2026-12-14

- Fix false warnings about new minima when two nearby IR bands shift together.
  If a band splits, the depth comparison now favours the closest match.

## v0.7.3 — 2026-12-14

- Use `irspec process --plot` to inspect the fitted baseline against the
  original trace and see the result in %T. The SVG caption lists the
  corrections and their settings.
- Keep unflagged %T values exact when despiking alone.

## v0.7.2 — 2026-12-14

- `irspec process --despike` replaces isolated spikes and reports the count.
  `--smooth N` applies a cubic Savitzky-Golay filter. Both work in absorbance.

## v0.7.1 — 2026-12-14

- Add `irspec process` for plain CSV and SPA files. Request a baseline
  explicitly. Each new CSV has a JSON record of the input hash, settings,
  measurements and warnings about bands in flat windows or new minima.

## v0.7.0 — 2026-12-14

- Estimate and preview an IR baseline in absorbance with PCHIP anchors,
  asymmetric least squares or a constant offset from flat windows. The
  Python functions keep fitting and subtraction separate.

## v0.6.8 — 2026-12-13

- Matplotlib now makes room below deep IR peaks when a short panel would
  cut off the wavenumber. Labels at the sides face into the plot.
- The TeX style's version (`tex/irspec.sty` and its wheel copy) is back in step with
  the package (0.6.8); the 0.6.7 and 0.6.8 bumps had left it at 0.6.6.

## v0.6.7 — 2026-12-13

- On Windows, use forward slashes for CSV paths in generated Markdown, TeX,
  figure lists and GC integration reports. TeX can now read the paths without
  treating directory separators as commands.

## v0.6.6 — 2026-12-09

- License by component (the author): `irspec.sty` (and its identical copy in the wheel),
  with the CTAN bundle's manual and readme, now under the LaTeX Project Public License
  1.3c or later, maintenance status `maintained`; the Python program and everything else
  stay MIT. New `LICENSE-LPPL-1.3c.txt`; the style's header carries the notice; the
  README, the CTAN readme and the manual say so; the package metadata reads
  `MIT AND LPPL-1.3c`. The CTAN bundle now ships the LPPL text instead of the MIT one.
  Earlier releases stay MIT for whoever has them. No change to what the package does.

## v0.6.5 — 2026-12-06

- Document standalone and session calibration workflows, with command-line
  examples and a worked LaTeX example in the manual.

## v0.6.4 — 2026-12-06

- Export Shimadzu quantitation runs in `irspec session`. Keep calibration settings
  in the manifest and write a TeX snippet for each run.

## v0.6.3 — 2026-12-05

- Draw calibration figures with `\irspeccalibration`. Plot the standards, a
  supplied line or polynomial, an equation and optional replicate bars and
  unknown-sample guides.

## v0.6.2 — 2026-12-05

- Add `irspec calibrate` to evaluate the instrument's calibration or fit a new
  model to the standards, calculate unknown concentrations and print a TeX call.

## v0.6.1 — 2026-12-04

- Move Palleros figure extraction into irspec as `irspec palleros`, with `page`, `auto`,
  `crop` and `build` for the user's own copy of the book PDF.

## v0.6.0 — 2026-12-04

- Rename private TeX internals to use the irspec namespace. Public commands, keys
  and the nulabreport integration retain their names and render as before.
- Add a CTAN bundle builder with the style, a short LaTeX manual and its PDF,
  installation notes and the MIT licence.

## v0.5.0 — 2026-12-04

- One version for everything: the Python package and `irspec.sty` (both copies) now
  carry the same number, 0.5.0, and a test fails when they differ. The style file had
  its own number (v0.4.0, then v0.4.1 with the caption keys); from here every release
  bumps both together. No behaviour change.

## v0.4.13 — 2026-12-04

- Document report, plain and custom caption looks with standalone LaTeX
  examples. Advance the bundled `irspec.sty` to v0.4.1.

## v0.4.12 — 2026-12-04

- Add report and plain presets for numbered TeX captions, with separate
  controls for size, shape, label separator and justification. Accept irspec
  setup keys as LaTeX package options.

## v0.4.11 — 2026-12-04

- Set the upper and lower skips of numbered TeX captions separately. Options
  passed through `caption style` take precedence over the caption skips.

## v0.4.10 — 2026-11-26

- Remove the extra centered-list padding around `[none]` plots with
  numbered captions.

## v0.4.9 — 2026-11-26

- Default numbered plot captions to centered footnote-size italics with a
  period after the figure number. Set their caption options with `caption style`
  and the space above and below with `captionskip` in `\irspecsetup`.

## v0.4.8 — 2026-11-26

- Remove the retired TeX fallback from the source tree and wheel. The
  standalone `irspec.sty` has built the generated figures since 0.4.2.
  The LuaLaTeX and pdfmd recorder tests verify the loaded style. A package-data
  test replaces their checks for the retired file and verifies that only the
  standalone style ships.

## v0.4.7 — 2026-11-26

- Explain that `\irspecbeforefloat` runs for `[H]` plots and full-width
  gels in the text flow. The page builder places `[t]` floats and determines
  their spacing.

## v0.4.6 — 2026-11-26

- Name the default TeX trace colour `irspecred` and the gold `irspecgold`.
  The legacy names `nuirred` and `nugold` remain available and respect
  any definitions already in effect.

## v0.4.5 — 2026-11-26

- Load TikZ's `positioning` library so standalone plots can use relative
  node placement in annotations.

## v0.4.4 — 2026-11-26

- Report managed TeX links that shadow a newer style and clear stale link
  records during install and unlink.

## v0.4.3 — 2026-11-26

- Preserve project-local `irspec.sty` files and symlinks during PDF builds.
  Builds copy the bundled style when the project has no local copy.

## v0.4.2 — 2026-11-26

- Generated TeX and peer-share Markdown load `irspec.sty` for standalone
  figures. PDF builds copy the bundled style beside the source, and
  `session --build auto` uses pdfmd when available.

## v0.4.1 — 2026-11-25

- Added `irspec tex link` to make `irspec.sty` available through `TEXMFHOME`.
  Use `--status` to see which copy TeX finds and `--unlink` to remove an
  irspec-managed link.

## v0.4.0 — 2026-11-25

- Added `irspec.sty` as a standalone LaTeX package for CSV plots, stacks,
  overlays, stack pages and annotated gels. The Python distribution bundles
  the same style file.

## v0.3.12 — 2026-11-15

The tests of the four tools moved in 0.3.6-0.3.9 pass with every Pillow version CI installs.

- Their recorded images are compared by their decoded pixels, not by the file's bytes: the bytes of
  a PNG depend on the Pillow and zlib build (Python 3.9 gets Pillow 11.3, 3.13 gets 13.0), the
  pixels did not change across 11.3, 12.3 and 13.0. A file size printed by a tool is not compared,
  for the same reason. Every other output is still compared byte for byte.
- `irspec tlc` no longer passes Pillow's deprecated `mode=` to `Image.fromarray` (a warning on
  Pillow 11.3 and later); its images are pixel for pixel what they were.

## v0.3.11 — 2026-11-15

`irspec plot --backend r` draws UV-Vis and GC figures too.

- The R script draws them as the matplotlib backend does: labels above the band at the measured
  TeX positions, the GC crop's gap, the `600 000` y ticks and the kinds' minor x ticks. The trace
  is clipped to the frame and the labels are not.
- `irspec.R --layout` also prints each figure's x limits and x ticks. IR figures are unchanged.

## v0.3.10 — 2026-11-14

`irspec plot` draws UV-Vis and GC figures with matplotlib.

- Draw labels above the band as the TeX figure does: the x value as the peak list gives it, the
  compound's name above it, a grey leader from just above the peak, a white box behind the text,
  nothing clipped but the trace. Positions were measured on the TeX figure and the tests hold the
  matplotlib PDF to them.
- Draw a GC crop's excluded range as a gap, clamp a GC run taller than its `ymax` to the frame,
  print GC's y ticks as `600 000`, put one minor x tick between labelled ones on GC and four on
  UV-Vis, and widen the left margin for long y tick labels.
- IR figures are unchanged. The R backend still draws IR figures only, and matplotlib still
  refuses `fan` labels.

## v0.3.9 — 2026-11-14

Straighten and clean page photos into PNGs and size-budgeted JPEGs with `irspec scan`.

- Move nulabreport's `scan_clean.py` into irspec with its existing options and output.
- Check generated files and command output against recordings on synthetic inputs.

## v0.3.8 — 2026-11-14

Measure synthetic or photographed gels, calibrate band masses and write labelled figures
with `irspec gel`.

- Move nulabreport's `gel_tool.py` into irspec with its existing options and output.
- Check generated files and command output against recordings on synthetic inputs.

## v0.3.7 — 2026-11-14

Turn tlc plate images or pdf pages into black-line contour pngs with `irspec tlc`.

- Move nulabreport's `tlc_contour.py` into irspec with its existing options and output.
- Check generated files and command output against recordings on synthetic inputs.

## v0.3.6 — 2026-11-14

Digitize ms and nmr spectrum pictures into csvs, peak tables and tex calls with `irspec spectrum`.

- Move nulabreport's `spectrum_digitize.py` into irspec with its existing options and output.
- Check generated files and command output against recordings on synthetic inputs.

## v0.3.5 — 2026-11-14

Edit UV-Vis picks and GC compound requests from the command line.

- UV-Vis `peak add` keeps the exact wavelength and computes its label height; `remove`
  uses a 5 nm window.
- GC `peak add` accepts a time and optional name; `remove` uses the entry's retention-time window.
- `clear` empties UV-Vis picks; `auto` restores stored picks. For GC, both restore
  automatic picking, leaving solvent requests intact.

## v0.3.4 — 2026-11-14

Use the same GC run for a full chromatogram and a crop in a batch.

- Repeated inputs share one stem and CSV pair, with a chromatogram for each entry.
- Refuse two crops of the same file before writing; different files with matching names
  keep distinct stems.

## v0.3.3 — 2026-11-14

The session's report is named after what the folder holds.

- `irspec session` names its markdown, `.tex` and PDF after the folder's kind: `gc_<dd-mm>` for
  chromatograms, `uvvis_<dd-mm>` for UV-Vis scans, `figures_<dd-mm>` for a folder with several
  kinds; an IR folder keeps `ir_<dd-mm>`. A report written under the old name by an earlier run
  stays where it is. `--md-name` still chooses the name yourself.

## v0.3.2 — 2026-11-13

Save each GC figure's triangulation and integration tables in the session.

- Write `integrate/STEM.txt` and, for a crop, `integrate/STEM_crop.txt`, as
  `irspec gc integrate` prints for that figure's data and analysis settings.
- Fill the Known/Error columns from `known`, list table paths in `--json`, and
  keep `integrate/` in place when the session runs again.

## v0.3.1 — 2026-11-13

Draw GC chromatograms alongside spectra in a session.

- File `.RAW` runs into `gc/`, write archival and plain CSVs, and label the
  full run and optional trimmed, corrected, or gapped crop as `irspec gc batch` does.
- Keep only requested peaks in the retained crop; keep the full run's requests intact.
- Preview GC runs, edit figure limits, and save named peaks and detector labels in
  `figures.json`; use the PDF for rendering GC figures.

## v0.3.0 — 2026-11-13

Read Thermo Xcalibur GC chromatograms with `irspec gc`. 0.3 opens the GC line: nothing of
0.2 changes or breaks, and the GC slices that follow are 0.3.x.

- Move nulabreport's GC tool here with unchanged output: acquisition details,
  archival and plain CSVs, trimming, baseline correction, excluded ranges,
  peak areas and report tables, verification and batch Markdown.
- Check all 18 recorded commands against the author's anonymised run,
  including the baseline-corrected LR4 figure with its acetone front removed.

## v0.2.31 — 2026-11-12

- Correlate only requested grid points within both spectra's measured ranges
  (I1.2). Restricted comparisons report their actual range on stderr. With
  fewer than two shared grid points, the command exits with status 2 and both
  measured ranges, without printing correlations. Full coverage keeps the
  existing output.

## v0.2.30 — 2026-11-12

- The bundled TeX figure macros pick up review fixes from nulabreport v1.31.30: an empty
  `overlay colors` palette is a LaTeX error that names the setting and goes on with the
  default palette (it divided by zero), the plot cache key includes the inherited font,
  and a dedicated spectrum page keeps a bare caption.

## v0.2.29 — 2026-11-12

- Preserve percent signs in CSV filenames in generated TeX (I2.5).

## v0.2.28 — 2026-11-12

- Clip preview line segments to the frame before rasterising tight crops (I4.3).

## v0.2.27 — 2026-11-12

- Report truncated VSPD headers and VQUD configuration fields as input errors (I4.4).

## v0.2.26 — 2026-11-12

- Resolve SPA batch CSV references from the Markdown location (I3.5), a deliberate
  departure from the legacy scripts recorded in the spa_batch_md oracle case.

## v0.2.25 — 2026-11-12

- Report unreadable figure descriptions and CSV files as matplotlib export errors (I5.4).

## v0.2.24 — 2026-11-12

- Preserve an explicit empty peak selection when clearing an empty automatic list (I4.5).

## v0.2.23 — 2026-11-12

- The standalone R backend qualifies colliding stems by the differing input path
  before drawing (I5.2), and preflights all requested format filenames. Its names
  agree with Python, remain stable on reordering, and leave other names intact.

## v0.2.22 — 2026-11-12

- PDF export and matplotlib allocate filenames across all figures and requested
  formats before writing (I5.1), including SVG suffix collisions. Qualifiers come
  from input paths, never processing order; non-colliding names stay unchanged.

## v0.2.21 — 2026-11-12

- Allocate session and organiser CSV names before processing any spectrum (I2.2).
  Qualify colliding names with their source path, leave other names intact, and
  report both inputs and their new names. Saved names survive reordering and
  re-runs; duplicate inputs are refused. Preview and peak editing use these names.

## v0.2.20 — 2026-11-12

- Widen equal automatic y bounds by one existing layout tick step on each
  automatic side (I5.3). The zero-span tick rule uses exponent zero and its first
  1–2–5 multiplier, hence a step of 1; the kind's measured padding then applies.
  Equal or reversed fully explicit limits still fail. No new margin constant.

## v0.2.19 — 2026-11-12

- Round automatic UV-Vis upper limits upwards on the existing layout tick step,
  derived from the trace and label range, so weak signals and labels fit (I4.2).
  Keep the existing 8% label headroom; explicit limits are unchanged.

## v0.2.18 — 2026-11-12

- Preview and session share QUANT-IR scale selection: `peak_a` takes precedence
  over `cl` when both are present (I4.1).

## v0.2.17 — 2026-11-12

- Manual `peaks` requests reuse the nearest-local-extremum picker, avoiding a
  neighbouring band's slope (I3.3). Retain its existing 15 cm⁻¹ window and
  three-sample extremum order so all manual picking follows the same rule.

## v0.2.16 — 2026-11-12

- SPA convert and batch use the detected axis for automatic band picking and label
  placement (I3.2). Existing prominence and label gaps retain their native units.

## v0.2.15 — 2026-11-12

- Convert absorbance SPA traces and peaks to %T in sessions and previews; retain
  the original absorbance in archival CSVs (I2.3).

## v0.2.14 — 2026-11-11

- Escape free-text captions and labels in one pass, including carets and tildes.

## v0.2.13 — 2026-11-11

- Resolve relative pdfmd paths before changing to the session folder.

## v0.2.12 — 2026-11-11

- Reject malformed manifest structures with a useful error before merging.

## v0.2.11 — 2026-11-11

- Session JSON reports expected pdfmd and picture export failures.

## v0.2.10 — 2026-11-11

- Empty image traces stop with a digitisation failure and retain their session check log.

## v0.2.9 — 2026-11-11

- `jdx batch` and default `jdx convert` filenames escape path and reserved characters in
  titles, name maps and overrides. CSV display names stay intact. Derived destinations are
  checked for symlink escapes before writing either batch CSV.

## v0.2.8 — 2026-11-11

- Sessions reject reference names that are paths, including names from `cas_names.json`.
  Reference CSVs, image overlays and logs must resolve inside their destination directories;
  an existing symlink pointing outside is refused before conversion starts.

## v0.2.7 — 2026-11-11

- Sessions classify QUANT-IR absorptivity from the full parsed JCAMP header, including units
  after long headers or with spaces before `=`. Such spectra always require `peak_a` or `cl`.
  The absorptivity converter also checks the parsed units, rather than matching comment text.

## v0.2.6 — 2026-11-11

- `a2t` rejects negative decimal precision before opening its output. CSV writes replace the
  destination atomically, so a formatting failure preserves an existing or in-place input file.

## v0.2.5 — 2026-11-11

UV-Vis figures in a session: the second plot kind (roadmap item 6).

- A Shimadzu `.vspd` scan in a session folder is filed into `uv/` and drawn as a UV-Vis figure
  (absorbance against wavelength, the scan's own range, nulabreport's `\labplot[kind=uvvis]`),
  beside any IR spectra in the same folder. Its CSVs are what `irspec vspd convert` writes; its
  peaks are the picks stored in the file, written into the manifest on the first run and labelled
  above their bands; the figure gets the `ymax` that leaves room for the labels (without it they
  push the plot onto a page of its own). `xmin`/`xmax` crop it and leave out the picks outside.
  The figure's peak list is, character for character, what `irspec vspd peaks` prints for the same
  range, and the frame of the TeX figure is the measured one (one page; with the full package
  and with the bundled TeX style).
- `irspec preview` and `session --preview` draw a `.vspd` (left to right, bands up); a loose file
  with no manifest entry takes the kind of its extension. `irspec edit` sets and unsets keys on a
  UV-Vis entry; `peak` is refused with a message (edit `peaks` in the manifest), as matplotlib
  and R refuse to draw one: use the PDF.
- `session` stops with the file and the reason, not a traceback, when a UV-Vis crop leaves no
  data or the file cannot be read.

## v0.2.4 — 2026-11-11

The registry of plot kinds learns what UV-Vis needs, before UV-Vis is registered; IR, still the
one kind, draws byte for byte what 0.2.3 drew (every output of a test session folder compared).

- A kind may have no fixed frame (the data's own ends), its own direction, no fixed tick list
  (then the smallest 1-2-5 step with at most 25 intervals), y scaled on the data inside the x
  frame instead of on all of it, and peak labels above the band: `figures.json` gains `apex`,
  the trace's height at each peak, beside `peaks`, and the TeX writer writes such a kind as
  nulabreport's `\labplot[kind=...]` with `x/apex/label/{}` peaks. One function works the frame
  out for `session`, `preview`, `edit` and matplotlib. The UV-Vis numbers were measured on the
  TeX figure first (docs/roadmap.md, item 6).
- A kind owns its folders: a loose file of its type is filed there, `session` writes the kind
  into a manifest entry in such a folder and refuses an entry whose `kind` is another kind's,
  and `session --json` says the folder's kind (`"mixed"` for several).
- `irspec plot` refuses a figure it cannot draw yet, with a message: the R backend (and
  `irspec.R` run on its own) draws IR figures only, matplotlib only IR's hanging labels.
- Tests: the mutation checks of 0.2.1-0.2.3 had run under an interpreter without numpy, so they
  showed nothing; re-run properly, they found three gaps, now covered (and CLAUDE.md says how a
  harness must run).

## v0.2.3 — 2026-11-11

The first UV-Vis tools (roadmap item 6), moved from the author's lab-report package with their
output unchanged:

- New `irspec vspd`: a Shimadzu LabSolutions UV-Vis spectrum (`.vspd`) to a `wavelength,absorbance`
  CSV (`convert`), what the file says (`info`), the peak picks stored in it as a
  `\labplot[kind=uvvis]` peak list with a `ymax` suggestion (`peaks`), and a check against the
  instrument's own text export (`verify`).
- New `irspec vqud`: a quantitation file (`.vqud`) to CSVs of the standards, the unknowns and the
  calibration line (refitted from each block of standards and compared with the fit the file
  stores); `info` reads a `.vqud`, `.vqut` or `.vqum` without writing anything. A reading cell
  made only of stars (any number) counts as no reading.
- New dependency: `olefile` (BSD, pure Python, 115 kB), which reads the OLE2 container both
  formats are.
- Test files: the author's own UV-Vis scan and two quantitation files, anonymised (other groups'
  rows, names, the instrument serial number and the institution removed; `tests/data/README.md`).
  The output of both commands on them, and on the original files, is byte for byte what the
  original scripts wrote.

## v0.2.2 — 2026-11-11

The registry of plot kinds (roadmap item 6), with IR as its one kind: what irspec had hard-wired
for IR (the frame, the ticks, the x title, the padding, the TeX macro, the folders and the code
that reads and processes a file) is now one entry in `src/irspec/kinds.py`, shaped like
nulabreport's own plot kinds, and `session`, `preview`, `edit`, the TeX writer and the
matplotlib backend read it from there. Nothing an IR folder makes changes: every output of a test
session folder (the `--json` objects, the text previews, `.md`, `.tex`, CSVs, `figures.json`, the
matplotlib SVG and every exit status) is byte for byte what 0.2.1 made.

- A manifest entry whose `kind` this irspec does not know is refused, with the file and the
  reason, by `irspec session` (exit 1; 0.2.1 drew it as an IR spectrum), `session --preview`,
  `irspec preview` and `irspec edit … peak` (exit 2). `edit set`, `unset`, `move` and `remove`
  still work on it, and their `--json` reports the entry's `kind` as stored. A broken
  `manifest.json` now stops `session` with a message instead of a Python traceback.
- `irspec preview` takes its x tick labels from the same list as the figures (4,000 to 1,000 every
  500), so a crop below 1,000 cm⁻¹ no longer shows a 500 tick that the figure does not have.

## v0.2.1 — 2026-11-11

Fixes, found by comparing every output of one session folder byte for byte before a refactor.

- A second `irspec session` run no longer files what `--build latex` wrote (`ir_<dd-mm>.tex`,
  the bundled TeX style, and a failed run's `.aux` and `.log`) into `other/`; they stay
  beside the report, as the `.md` and `.pdf` always did.
- `irspec edit set xmin=4000` (or `xmax=650`) with the other x limit unset is refused (exit 2,
  nothing written): the unset one is the default, 4000 or 650, and the figure would have no width.
  0.2.0 wrote it, and `irspec plot` then stopped with a Python traceback.
- Limits edited by hand into `manifest.json` that make no frame (`ymin` above `ymax` or above
  the whole spectrum, an `xmin` not below `xmax`) stop `irspec session` with the file and the
  reason, before `figures.json` is written, instead of inside lualatex. `irspec plot`
  (matplotlib) names the figure instead of printing a traceback; the R backend already did.

## v0.2.0 — 2026-11-11, the command-line foundation

Roadmap item 1: a folder can be edited, previewed and read by a script without opening
`manifest.json`. From this release every landed change gets its own patch version (0.2.1,
0.2.2, ...) and its own entry here; a new minor version only for a break (README
"Versioning"). The `--json` objects are now frozen within 0.2.x: keys are added, never renamed
or removed.

- The manifest keys `xmin`, `xmax` and `ymax` now do what they say, in every drawing. `xmin` and
  `xmax` crop the x axis (cm⁻¹; `xmax` is the left edge), `ymax` is the top of the y axis, as
  `ymin` is the bottom; the TeX figure (as pgfplots keys in the `\irspectrum` call), `irspec plot`
  (matplotlib and R) and `irspec preview` / `session --preview` take them, and so does
  `figures.json` (optional keys, `SPEC_VERSION` stays 1). The padding of the frame is the same
  fraction of the span from the bottom to the top whatever sets them, and the y axis still
  scales to all of the data when a crop is set: both measured on the TeX figure (`ymax` 100 and
  110, `ymin` 20 with `ymax` 105, crops 950-2930 and 1000-3000). The preview's JSON gains `xlim`
  and `ylim`. `irspec edit set` refuses a lower limit that is not below its upper one (exit 2,
  nothing written). Without these keys nothing changes. Roadmap item 1a, last open part.
- New `--json` on `irspec session DIR` (a real run) and on `irspec peaks`. `session --json` prints
  one object on stdout, `{kind, folder, dry_run, moves, spectra, outputs, build}` (each spectrum:
  file, title, name, axis, peaks, n_peaks, ymin, csv, plain; `outputs` the files written, `build`
  the resolved mode and whether it worked), and the usual progress lines go to stderr;
  `--dry-run --json` gives the moves only. A build that fails after the work was done (for
  instance `--formats` without a PDF) still prints the object, with `"build": {"ok": false,
  "error"}`, and exits 1; a stop before the build (a QUANT-IR file with no `peak_a`) prints no
  object. `peaks --json` prints `{kind, file, format, axis, mode, peaks, bands, peaklist,
  ymin_suggestion, ymax_suggestion, settings, written}` instead of the review table (without the
  flag the output is byte for byte what it was); `peaks` are the `[wavenumber, label_y]` pairs
  everywhere, and the intensity at each is `bands`. Second part of roadmap item 1b.
- **Changed (unreleased output):** in `irspec preview --json` and `session --preview --json` the
  key `kind` (`spa`, `jdx`, `csv`) is now called `format`, and `kind` means the plot kind, `"ir"`,
  which every `--json` object now carries, `irspec edit`'s and the top level of
  `session --preview --json` too. The plot kind is how later kinds
  (UV-Vis, chromatograms; roadmap item 6) will be told apart. In `manifest.json` and
  `figures.json` an optional `kind` is read (absent means `ir`; any other value is refused, not
  drawn as IR) but not yet written, and `SPEC_VERSION` stays 1.
- New [`docs/schema.md`](docs/schema.md): every key of `manifest.json`, `figures.json` and the
  `--json` output of `session`, `peaks`, `preview` and `edit`, with the rules for stdout, errors
  and the two versions. `tests/test_json.py` fails when a key irspec writes or prints is missing
  from it.
- New `--build auto|pdfmd|latex|none` on `irspec edit` (with `--md-name` and `--pdfmd`): after the
  edit, re-run `irspec session` on the folder with that build mode, so the markdown,
  `figures.json` and PDF follow it. Off by default (as before: the manifest only); `none` rebuilds
  the markdown and `figures.json` without a PDF. An edit that changes nothing still rebuilds. When
  the rebuild fails the edit stays written, the reason goes to stderr and the exit status is 3.
  With `--json` the one object gets `"build": {"mode", "ok"[, "error"]}` and the session's progress
  goes to stderr. `show` refuses `--build`. Fourth part of roadmap item 1a.
- New `irspec edit DIR FILE move --to POSITION` and `irspec edit DIR FILE remove`. `move` puts the
  entry at POSITION in `manifest.json` (1 first, `last`, a number past the end means last, below
  1 is exit 2) and keeps the order of the others, so the figures move in the report; already
  there changes nothing. `remove` takes the entry out of the manifest and moves its spectrum
  file to `DIR/removed/` (never deleted, never overwritten: a name already there is exit 2 and
  changes nothing; the manifest is put back if the move fails), which `session` does not scan,
  so the next run does not list the spectrum again. `csv/` and `plain/` copies stay. `--json`
  prints the position change, or the whole removed entry and its new path. Third part of roadmap
  item 1a; `rename` is `set name=`, and re-running the session (`--no-build`) is not in it.
- New `irspec session DIR --preview [--width N] [--height N] [--ascii] [--json]`: the planned file
  moves exactly as `--dry-run` prints them, then every spectrum in the folder (loose, or already in
  `SPA/` and `jdx/`) drawn as `irspec preview` draws it, headed by the title, `csv/` and `plain/`
  names the file will get; pictures in `img/` are listed, not drawn. It writes nothing (no folder,
  manifest, figure list, report or moved file). An existing `manifest.json` and `--title` are
  honoured. `--json` prints one object `{"moves", "spectra", "images"}`; exit 1 when a spectrum
  could not be read (it is listed with its error, the others are shown), 2 for a folder that is
  not one or has no spectra. Second part of roadmap item 1c; `--stack` and `--image` are not in it.
- New `irspec preview FILE [--width N] [--height N] [--ascii] [--json]`: one spectrum (`.SPA`,
  `.jdx` or CSV) printed as plain text, with the wavenumber axis from 4000 to 650 left to right,
  the figure's y limits, the picked peaks marked and numbered, and a block with the detected axis
  (and the absorbance to %T conversion of a `.jdx`), the points, the ranges and the peaks with
  their label heights. Braille dots on a UTF-8 stdout, else (or with `--ascii`) `. : * |`; the
  terminal's width on a terminal, 80 columns otherwise. The peaks and `ymin` come from
  `irspec session`'s own code, and from the folder's `manifest.json` when the file is listed in
  it, so the preview shows the edits of `irspec edit`. `--json` prints one object and no plot;
  exit 2 with the reason on stderr for a file that cannot be read. First part of roadmap item 1c
  (`--stack` and `--image` are not in 0.2.0). Nothing is written.
- New `irspec edit`: `irspec edit DIR FILE set KEY=VALUE ...`, `irspec edit DIR FILE unset KEY ...`
  and `irspec edit DIR show [FILE] [--json]` change or show `manifest.json` without a text
  editor (keys: `title`, `axis`, `name`, `ymin`, `ymax`, `xmin`, `xmax`, `threshold`,
  `prominence`, `distance`). Atomic write, order and layout kept, idempotent, prints the old and
  new value (`--json`: one object), errors on stderr with exit 2 (1 for a missing manifest).
  First slice of roadmap item 1a (the figures read `xmin`, `xmax` and `ymax`: see above).
- `irspec edit DIR FILE peak add X ...`, `peak remove X ...`, `peak clear` and `peak auto`:
  second slice of roadmap item 1a. `add` snaps each wavenumber to the nearest local band
  (`find_peaks_manual`, through the code `session` itself uses, so the label heights are
  session's), `remove` takes out the stored peak nearest X within 15 cm-1, `clear` leaves none,
  `auto` picks again with the entry's `threshold`/`prominence`/`distance` and replaces hand
  edits, saying what it dropped. Same conventions as `set`/`unset` (atomic, idempotent, old ->
  new, `--json`, exit 2/1); the spectrum is read as `session` reads it, exit 2 when there is none.
- `"peaks": []` in the manifest now means "no peaks" (it used to be picked again by `session`,
  as if the key were missing), so a cleared or emptied list survives a re-run. Delete the key to
  pick again, as before.

## v0.1.0 — 2026-10-16, the first release

The changes since the last development snapshot (0.0.5) come first; the list after
them is everything the release holds.

- `irspec session`: a book figure (`--palleros` in the manifest's `args`) with `check` set
  to the band positions printed in the book takes those positions as its peaks (it asks
  `digitize` for `--peaklist`); a hand-edited `peaks` still wins. Verified on the
  Palleros IR figure of the author's coursework: both CSVs byte-identical to the ones the
  recipe made by hand. (The figure is a textbook page and is not in this repository, so
  the test uses a stand-in for the digitiser.)
- A new reference entry starts with a readable title (compound name from
  `cas_names.json`, else the title inside the `.jdx`) instead of the file stem.
- Fixed: a second run moved `figures.json` (written by the first) into `other/`.
- Fixed: two figures with one name no longer write one picture over the other
  (`NAME`, `NAME-2`, ...).
- Fixed: `ResourceWarning` from reading a `.SPA` (file not closed).
- `pdfmd` is found as `--pdfmd`, `$PDFMD` or `pdfmd` on the PATH, in one place for both
  `session` and `ir_organize`; the path of the author's own checkout is no longer built in.
  An installed `pdfmd` command is run as it is, not through Python. `session` prints which
  build (pdfmd or lualatex alone) made the PDF.
- `python -m irspec` works.
- `legacy/` (the original scripts, the tests' oracle) is removed; it stays in the git history
  under the tag `legacy-oracle`. The sixteen commands are compared with what the
  original scripts did (recorded in `tests/data/differential_expected.json`) and the
  author's phenacetin CSVs.
  `ir_organize` stays as a module (nulabreport's `ir_organize.py` forwards to it) and
  `session` is its successor for new work; the two share one set of functions.
- Development status Alpha; PyPI keywords and classifiers.

Everything in 0.1.0:

- `irspec session DIR`: a folder of `.SPA`, `.jdx` and SDBS-style pictures in;
  archival and plain CSVs, peak lists, a manifest, a figure PDF out.
- `irspec export PDF` and `session --formats`: PNG, TIFF and SVG (outlined or
  with editable text) from the figure PDF, one file per spectrum.
- The figure PDF is built by nulabreport's `pdfmd` when it is installed, else by
  plain `lualatex` from a generated `.tex` that uses the bundled TeX style.
- The older tools as sub-commands: `spa`, `jdx`, `peaks`, `digitize`, `a2t`,
  `absorptivity`, `corr`.
- `figures.json`, written by `session`: the renderer-neutral figure list
  (`SPEC_VERSION = 1`, plain text, csv paths relative to the file).
- `irspec plot DIR [--backend matplotlib|r]`: the figures drawn without TeX, into
  `figures/matplotlib/` or `figures/r/`. matplotlib: png, tiff, pdf, svg,
  svg-text; R (`data/irspec.R`, also runnable alone with `Rscript`): the same five
  (pdf and svg need an R with working cairo).
- STIX Two Text (Regular, Italic) and STIX Two Math bundled, unmodified, under the SIL OFL
  1.1 (`data/fonts/`, with `OFL.txt`); matplotlib, R and the plain-lualatex fallback use
  them when STIX Two is not installed. One shared geometry, `layout.py`, measured on the
  TeX figure.

## Development history, unreleased

0.0.1 to 0.0.5 were private development snapshots: never tagged, never pushed,
never installed by anyone else, and numbered before the versioning rules were
written. They are kept in the git history as they were.

| Snapshot | What it added |
|---|---|
| 0.0.5 | PNG, TIFF, SVG export (`irspec export`, `session --formats`) |
| 0.0.4 | the `irspec` command and `irspec session` |
| 0.0.3 | `Figure` (the renderer-neutral description), `texout` (Markdown and plain-TeX writers), the bundled TeX style |
| 0.0.2 | the eight scripts as the `irspec` package, differential test against the originals |
| 0.0.1 | the eight scripts from nulabreport `tools/`, copied unchanged into `legacy/` |
