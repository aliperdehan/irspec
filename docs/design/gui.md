# The GUI

True as of irspec 0.8.0 (2026-12-26). How to use it: README.md, "In a window".

## What holds

- Built like Colophon, pdfmd's editor (decided 2026-11-25): Python serves a local web page, and later a thin native shell
  opens it (Swift on the Mac, .NET on Windows). Until then it opens in the normal browser. It is meant for other people too.
- It invents nothing: it calls the same functions as the commands (commands.md, "Principles"). Every change is one that a
  command could make, saved in `manifest.json`; raw files are never changed. The matching command stands under the plot.
- The look is the author's sketch A2 (2026-12-26). Left: the spectra by kind, each with a small trace. Middle: the plot, with
  the tabs Edit, Compare and Figure, undo and redo, and Export. Right: Title, Range, Clean up, Peaks. A control that does
  not work yet is left out, not greyed.
- No new dependencies, plain JavaScript, no build step.
- Zooming moves the view only. The figure's range is a setting of its own (step 2: the handles on the axes).
- The page chooses its own ticks and label places, because they change with the zoom; the label heights in the manifest are
  made for the printed page. Everything else that is drawn comes from irspec.

## How it is built

| File | What it does |
|---|---|
| `gui.py` | the command and its options |
| `gui_server.py` | HTTP and the checks, after pdfmd's `pdfmd_serve/shell.py` |
| `gui_api.py` | the calls, without HTTP |
| `data/gui/` | the page: `plot.js` draws, `app.js` does the rest |

| Call | Answer |
|---|---|
| `GET /api/folder` | the list, from `session.plan_folder`, which `session --preview` uses too |
| `GET /api/spectrum?file=` | the object of `irspec preview --json --points`, with title, axis names, limits and the command |
| `GET /api/revision` | a code that changes with the manifest, `cas_names.json`, an input file or `plain/` |

- The checks, in this order: the Host is this server, the Origin too when there is one, then the key. The key is new each
  time, travels once in the address and becomes a cookie that scripts cannot read. A request with a body is not read. The
  page may load nothing but its own files, and text from a file is only ever set as text.
- `file` is looked up in the list and never used as a path, so only listed files are opened.
- `tests/test_gui.py` compares the answers with what the commands print. The page itself is looked at in a real browser.

## Steps

One version for each, and the author tries it before the next.

### Step 2: peaks, title, range, undo and redo
Not built. `POST /api/edit` takes the words that follow `irspec edit DIR`, and the revision the page last saw: when the
manifest has changed since, nothing is written and the page reloads. Undo and redo put the manifest's text back.
Proposed, and still the author's to decide:
- The arrows on a peak need `peak move X --to Y` without snapping: `peak add` jumps back to the band.
- "How many" needs `peak auto --count N`, the N most prominent peaks.
- The first change in a folder without a manifest files the loose spectra into `SPA/`, `jdx/` and so on, as a session does.
  The window asks before it does.
- Files dropped on the window are copied into the folder.

### Step 3: clean up with a live preview
Not built. A slider asks for the corrected trace without saving; letting go saves it with `edit ... set process.…`. An AsLS
baseline with smoothing takes about 30 ms on the author's phenacetin (2026-12-26). The warnings get plain words; step 1
shows the command's own text.

### Step 4: the Figure tab and Export
Not built. The real figure, and every export irspec has: the TeX call, a standalone page, Markdown or TeX source, and the
pictures made without TeX. TeX is one way out, used when it is installed.

### Later
Not built. The Compare tab, controls for UV-Vis and GC, calibrations in the plot, and the Mac and Windows shells. Not planned:
library search, arithmetic between spectra, fitting of overlapping bands.

## Known limits of handing it out

- Apple's App Store does not suit it: an app there may not run `irspec`, `lualatex` or `pdftoppm` from elsewhere on the disk.
- Bundling Python with numpy and scipy is hundreds of megabytes.
- A signed download outside the store needs a paid Apple developer account; a build from source does not.
