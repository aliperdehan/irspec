# The GUI

True as of irspec 0.8.14 (2026-12-27). How to use it: README.md, "In a window".

## What holds

- Built like Colophon, pdfmd's editor (decided 2026-11-25): Python serves a local web page, and a thin native shell
  opens it (Swift on the Mac; .NET Framework on Windows). Without one it opens in the normal browser. It is meant for other people too.
- It invents nothing: it calls the same functions as the commands (commands.md, "Principles"). Every change is one that a
  command could make, saved in `manifest.json`; raw files are never changed. The matching command stands under the plot.
- The look is the author's sketch A2 (2026-12-26). Left: the spectra by kind, each with a small trace. Middle: the plot, with
  the tabs Edit, Compare and Figure, undo and redo, and Export. Right: Title, Range, Clean up, Peaks. A control that does
  not work yet is left out, not greyed.
- No new dependencies, plain JavaScript, no build step.
- Compare is a view: it is not saved in the manifest, because no command keeps a comparison. It begins with the spectrum one was
  looking at, and holds spectra of one kind, since they share the x axis. The colour goes by the place in the list, in the page,
  in the command and in the TeX, so the three always agree; taking one out moves the ones after it up. Six at most: a
  seventh colour cannot be told apart. The colours are those of `compare.py` (`COLORS`), checked for contrast and colour
  blindness on white and on the dark page. Spectra with different y axes can only stand one above another. Labels are off at
  first on a common axis, where two sets of them are a thicket, and on in separate panels, where the strongest bands get theirs first.
- Zooming moves the view only. The figure's range is a setting of its own, set by the handles on the axes or in its fields.
  **Use zoom** copies the one to the other (the author's yes, 2026-12-27), after which the plot is whole again. The frame goes a
  little beyond `ymin` and `ymax`, so the page takes that margin off first, or the figure would show more than the plot did.
  An axis that shows its whole range is not set, so it stays automatic; but a new x range always
  comes with y, because an automatic y axis fits what x shows and the picture would change. The numbers are rounded to about a thousandth of what is shown.
- Dragging draws a box and zooms to exactly that part, as Spectragryph does (the author's wish, 2026-12-26). So moving went to
  scrolling with two fingers, and to dragging with Shift; a pinch zooms both axes around the pointer. Safari has its own events
  for a pinch, the others send scrolling with Ctrl. The buttons keep the trace at its height, so it does not leave the view.
- A right click goes back one zoom, not to the whole at once as in Spectragryph: after one wrong box that is the same, and after
  a few zooms only the wrong one is lost. It never zooms in. **Show all** goes to the whole, and Reset takes back the zoom and
  the range, because people call both a crop (the author, 2026-12-27). Undo is for what is saved, so it leaves the zoom alone.
- A number can be dragged up or down, or scrolled once it is clicked; without the click the panel scrolls, so that no value
  changes by accident.
- Peaks of UV-Vis and GC are changed with the same clicks. irspec looks for the band only in an IR spectrum, so elsewhere the
  page takes the top of the band within 12 pixels of the click, or on a slope the sample under it.
- A GC label comes either from automatic picking or from a request in `compounds` and `solvent`, never both. So the first change by
  hand asks for all the labels that are shown, each by its time with two decimals; otherwise naming one peak would take the
  names off all the others. The last label cannot be removed, because a chromatogram with no request is picked automatically.
  A GC label cannot be moved: it stands at the top of its peak. A name cannot have a comma, since `compounds` is a list with commas.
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
- The Figure tab shows what a command draws, not a picture of its own: the page has `irspec plot DIR --only FILE` run in a process
  beside it, with a temporary folder as its `--out`. So a figure nobody waits for can be stopped, and looking writes nothing.
  TeX comes first because it is the reference; it took 4 s for one figure and 12 s the first time (2026-12-27), hence Python's
  stand-in, which differs only in the spacing of the y ticks and the margins. The panel serves both tabs.
- TeX, matplotlib and R are opt-in (the author, 2026-12-27: "for most people what they see in Edit is more than sufficient [...] so it
  should be saveable as well"). So the window can save its own plot, and that is the default in Edit. It is the one thing here
  that no command does: the page draws it (`picture.js`) with the class that draws the plot, without handles, always in light
  colours, with the font inside. The halo of a label is a second text below it, because not every
  program knows `paint-order`, and one that does not would paint it over the letters. The PNG says its resolution, by which Word sizes it. No PDF: a browser cannot write one without a library.
- Export of one spectrum does not depend on the others: a session stops at the first that cannot be drawn. Export of the
  whole folder is the session itself, so it saves the manifest; Undo and Redo go on from what it saved, unless someone else
  wrote the file meanwhile. Until it ends nothing else may change the folder.
- An export is started and then asked about, because Safari gives up a request that has no answer within a minute.
- Corners (the author found them "inconsistently squarish and roundish", 2026-12-27): what is pressed is round, what holds a
  value is a soft box, large surfaces are cards. Three variables in `app.css`; no other corner size. The top bar has the tabs of
  the sketch, an outlined pill and plain words; the grey switch is for settings only.
- No change is lost. The page sends the revision it has seen, and when the folder has changed since, nothing is written. `edit`
  itself compares the manifest once more just before it writes. Undo ends where another program changed the manifest.
- A change that leaves a spectrum impossible to draw is taken back at once and the reason shown.
- The page chooses its own ticks and label places, because they change with the zoom; the label heights in the manifest are
  made for the printed page. Everything else that is drawn comes from irspec.

- The shell for the Mac (`gui/mac/`, 0.8.13) has no logic of its own. It starts `irspec gui DIR --for-app`, which says where the page is in one line
  of JSON and ends when its standard input is closed. The system closes that also when the shell crashes, so no irspec is left behind,
  and it works the same on Windows, where a process has no parent to watch. One window and one irspec for each folder.
- The shell runs the user's own irspec, as the terminal finds it, alias included. It carries none itself: Python with numpy and scipy would
  be hundreds of megabytes. When none is found, the window says so and offers to name the command.
- The page offers a shell two functions, `appCommand(name)` for its menus and `appSettled()` before it closes. A key goes to the page first and to
  the menu only when the page has no use for it, so Ctrl/Cmd+Z is one step, not two.
- The shell for Windows (`gui/win/`, 0.8.14) does the same with .NET Framework 4.8, which is a part of Windows, and WebView2: 1.5 MB, where
  .NET 10 would have brought 130 MB along (decided 2026-12-27). It takes no other package for that reason. It runs the command through `cmd.exe`, which finds what a
  terminal finds, and gives it the folder in a variable, so that no sign in the folder's name means anything to `cmd`. A job object ends the
  TeX or R of an export with the app. A second start hands its folders to the first, so a folder has one window there, too.
- On Windows a file that is open cannot be moved or deleted, so a reader closes a spectrum as soon as it has read it. The temporary folder
  can be on another drive than the spectra, and then there is no relative path between them.
- A link to an exported file carries its name (`file=` in `/made`), so that the shell can open it in its own program. The server
  ignores the name; the shell opens only what lies in the folder.

## How it is built

| File | What it does |
|---|---|
| `gui.py` | the command and its options |
| `gui_server.py` | HTTP and the checks, after pdfmd's `pdfmd_serve/shell.py` |
| `gui_api.py` | the calls, without HTTP |
| `gui_jobs.py` | the commands that run beside the page |
| `gui/mac/` | the app for the Mac, not part of the Python package: `Server.swift` runs irspec, `FolderWindow.swift` shows the page, `App.swift` has the menus, `Check.swift` tests it all without a window on the screen |
| `gui/win/` | the app for Windows, not part of the Python package either: `Server.cs`, `FolderWindow.xaml.cs`, `FolderWindow.Menus.cs` and `Check.cs` do the same; `WindowFrame.cs` makes the title bar and `ChildJob.cs` the job object, both after Colophon's |
| `data/gui/` | the page: `plot.js` draws, `compare.js` draws several, `figure.js` has the Figure tab and Export, `picture.js` makes the plot a picture, `app.js` does the rest |

| Call | Answer |
|---|---|
| `GET /api/folder` | the list, from `session.plan_folder`, which `session --preview` uses too |
| `GET /api/spectrum?file=` | the object of `irspec preview --json --points`, with title, axis names, limits and the command; for GC also `requests`: the times and names asked for, whether picking is `automatic`, and the picker's settings |
| `POST /api/edit` | the `words` after `irspec edit DIR` (only `set`, `unset` and `peak`), the `revision`, and `file_first` when sorting the loose files was agreed; answers with the changes, the command, the list and the spectrum |
| `POST /api/try` | the same `words`, only `set` and `unset` of `process`: the spectrum they would give, nothing written |
| `POST /api/undo`, `/api/redo` | put back the manifest's text from before or after a change, and the files when that change sorted them; kept in memory while the command runs. `notice` says what could not be put back |
| `POST /api/add?name=` | the body is a dropped file. It goes into its kind's folder when there is a manifest, else it lies loose like the others |
| `POST /api/figure` | `file` and `by` (`tex`, `matplotlib`, `r`): starts to draw the figure, or finds the one drawn before |
| `POST /api/export` | also `formats`, `dpi`, and `all` for the whole folder: starts the export; with `only_say` only the commands and the folder |
| `POST /api/picture?file=&as=&part=` | the body is the PNG or SVG that the page made; saved in `figures/window/` |
| `GET /api/job?id=`, `POST /api/stop` | how a figure or an export stands (a figure asked for twice is stopped when both have left): `running`, `done` with its `files`, `failed` with the `error`, `stopped` |
| `GET /made?id=&n=` | file `n` of a job that is done, as it is |
| `GET /api/call?file=` | what `irspec plot --only FILE --tex-call` prints |
| `POST /api/compare` | `files`, `layout`, `labels`: the command that draws them and `r`, the likeness of each to the first (`irspec corr`). The same three as `compare` in `/api/export` and in a POST to `/api/call` mean the comparison; `/api/picture?compare=` has the files as a JSON list |
| `GET /api/revision` | a code that changes with the manifest, `cas_names.json`, an input file or `plain/` |

- The checks, in this order: the Host is this server, the Origin too when there is one, then the key. The key is new each
  time, travels once in the address and becomes a cookie that scripts cannot read. A change is a POST that must name this page as
  its origin and carry a content type that no form can send; its length is limited by `--max-file-size`. The page may load
  nothing but its own files, and text from a file is only ever set as text.
- The page asks one thing at a time, so an answer from before a change cannot land after it. A peak moved with the arrows is
  saved as one change, 0.7 s after the last key or as soon as something else is done.
- Constants of the page, not settings: the zoom speed, the 0.4 s without a step that end a pinch, the closest zoom, the label spacing, 12 pixels in which a click finds a band, 4 pixels between a click and a
  drag, 12 pixels below which a box counts as flat, ten steps for Shift with an arrow (`plot.js`); that 0.7 s, the 15 peaks
  listed before "more", the steps of a sliding number with the pixels for one step, and the ends of the sliders: stiffness 10² to
  10⁹, smoothing 5 to 31 points, further when a stored value is (`app.js`); 0.25 s between two questions about a running command, and
  the space between compared panels and from a band to its label there (`compare.js`),
  1440 pixels for the enlarged page (`figure.js`, `app.css`); 200 dpi for R's figure in the tab (`gui_api.py`); 0.1 s between two
  looks at a command and the last 900 characters of its error (`gui_jobs.py`).
- `file` is looked up in the list and never used as a path, so only listed files are opened.
- `tests/test_gui.py` compares the answers with what the commands print. The page itself is looked at in a real browser.

## Steps

One version for each, and the author tries it before the next.

### Later
Not built. `peak_a` for a QUANT-IR file, dropped pictures, and
calibrations in the plot. Not planned: library search, arithmetic between spectra, fitting of overlapping bands.

## Known limits of handing it out

- Apple's App Store does not suit it: an app there may not run `irspec`, `lualatex` or `pdftoppm` from elsewhere on the disk.
- Bundling Python with numpy and scipy is hundreds of megabytes.
- A signed download outside the store needs a paid Apple developer account; a build from source does not.
