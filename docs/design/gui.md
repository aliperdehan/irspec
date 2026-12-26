# The GUI

True as of irspec 0.8.5 (2026-12-27). How to use it: README.md, "In a window".

## What holds

- Built like Colophon, pdfmd's editor (decided 2026-11-25): Python serves a local web page, and later a thin native shell
  opens it (Swift on the Mac, .NET on Windows). Until then it opens in the normal browser. It is meant for other people too.
- It invents nothing: it calls the same functions as the commands (commands.md, "Principles"). Every change is one that a
  command could make, saved in `manifest.json`; raw files are never changed. The matching command stands under the plot.
- The look is the author's sketch A2 (2026-12-26). Left: the spectra by kind, each with a small trace. Middle: the plot, with
  the tabs Edit, Compare and Figure, undo and redo, and Export. Right: Title, Range, Clean up, Peaks. A control that does
  not work yet is left out, not greyed.
- No new dependencies, plain JavaScript, no build step.
- Zooming moves the view only. The figure's range is a setting of its own, set by the handles on the axes or in its fields.
- Dragging draws a box and zooms to exactly that part, as Spectragryph does (the author's wish, 2026-12-26). So moving went to
  scrolling with two fingers, and to dragging with Shift; a pinch zooms both axes around the pointer. Safari has its own events
  for a pinch, the others send scrolling with Ctrl. The buttons keep the trace at its height, so it does not leave the view.
- A right click goes back one zoom, not to the whole at once as in Spectragryph: after one wrong box that is the same, and after
  a few zooms only the wrong one is lost. It never zooms in. **Show all** goes to the whole, and Reset takes back the zoom and
  the range, because people call both a crop (the author, 2026-12-27). Undo is for what is saved, so it leaves the zoom alone.
- A number can be dragged up or down, or scrolled once it is clicked; without the click the panel scrolls, so that no value
  changes by accident.
- The arrow keys move a peak freely: `peak move` does not snap, `peak add` does. "How many" keeps the N most prominent peaks
  (`peak auto --count N`). The window asks before it sorts loose files into folders. Files can be dropped on it. (The author
  said yes to these four on 2026-12-26.)
- The first change in a folder does `irspec session DIR --setup`, not a whole session: one spectrum that cannot be drawn, such
  as a QUANT-IR file without `peak_a`, stops a session after the files have moved.
- Sorting the loose files can be undone (the author's wish, 2026-12-26). `session` writes what it moves into
  `.irspec-sorted.json` in the folder, before the first file moves, and `session --unsort` goes by it. In the folder, because
  it then travels with it and outlives the window; not in `manifest.json`, which is a plain list of spectra. In the window
  sorting is an undo step of its own.
- While a slider of Clean up moves, the page asks for the spectrum as the command would leave it (`/api/try`), and only for the
  newest place of the slider; letting go saves. That takes about 90 ms on the author's phenacetin (2026-12-26). The axes may
  grow meanwhile but do not jump.
- A baseline through points begins at the middles of the flat windows of `irspec process`. That is a place to start, not a fit,
  so placing is turned on at once. Points and peaks are both made by a click, hence the switch between them.
- The warnings are said in plain words by `processing.plain_words`; the commands keep the exact ones. The AsLS weight `p`, the
  order of the smoothing and the spike threshold are left to `irspec edit`, which the page then shows and keeps.
- No change is lost. The page sends the revision it has seen, and when the folder has changed since, nothing is written. `edit`
  itself compares the manifest once more just before it writes. Undo ends where another program changed the manifest.
- A change that leaves a spectrum impossible to draw is taken back at once and the reason shown.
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
| `POST /api/edit` | the `words` after `irspec edit DIR` (only `set`, `unset` and `peak`), the `revision`, and `file_first` when sorting the loose files was agreed; answers with the changes, the command, the list and the spectrum |
| `POST /api/try` | the same `words`, only `set` and `unset` of `process`: the spectrum they would give, nothing written |
| `POST /api/undo`, `/api/redo` | put back the manifest's text from before or after a change, and the files when that change sorted them; kept in memory while the command runs. `notice` says what could not be put back |
| `POST /api/add?name=` | the body is a dropped file. It goes into its kind's folder when there is a manifest, else it lies loose like the others |
| `GET /api/revision` | a code that changes with the manifest, `cas_names.json`, an input file or `plain/` |

- The checks, in this order: the Host is this server, the Origin too when there is one, then the key. The key is new each
  time, travels once in the address and becomes a cookie that scripts cannot read. A change is a POST that must name this page as
  its origin and carry a content type that no form can send; its length is limited by `--max-file-size`. The page may load
  nothing but its own files, and text from a file is only ever set as text.
- The page asks one thing at a time, so an answer from before a change cannot land after it. A peak moved with the arrows is
  saved as one change, 0.7 s after the last key or as soon as something else is done.
- Constants of the page, not settings: the zoom speed, the 0.4 s without a step that end a pinch, the closest zoom, the label spacing, 4 pixels between a click and a
  drag, 12 pixels below which a box counts as flat, ten steps for Shift with an arrow (`plot.js`); that 0.7 s, the 15 peaks
  listed before "more", the steps of a sliding number with the pixels for one step, and the ends of the sliders: stiffness 10² to
  10⁹, smoothing 5 to 31 points, further when a stored value is (`app.js`).
- `file` is looked up in the list and never used as a path, so only listed files are opened.
- `tests/test_gui.py` compares the answers with what the commands print. The page itself is looked at in a real browser.

## Steps

One version for each, and the author tries it before the next.

### Step 4: the Figure tab and Export
Not built. The real figure, and every export irspec has: the TeX call, a standalone page, Markdown or TeX source, and the
pictures made without TeX. TeX is one way out, used when it is installed.

### Later
Not built. The Compare tab, controls for the peaks of UV-Vis and GC, `peak_a` for a QUANT-IR file, dropped pictures,
calibrations in the plot, and the Mac and Windows shells. Not planned: library search, arithmetic between spectra, fitting of overlapping bands.

## Known limits of handing it out

- Apple's App Store does not suit it: an app there may not run `irspec`, `lualatex` or `pdftoppm` from elsewhere on the disk.
- Bundling Python with numpy and scipy is hundreds of megabytes.
- A signed download outside the store needs a paid Apple developer account; a build from source does not.
