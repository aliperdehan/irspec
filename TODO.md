# To do

Open work only: one short line per item, ending with its design in `docs/design/` (file: heading). The commit that
does the work deletes the line, or shortens it when a part is left. A new item gets its line here and its heading there.

## Faults

- [ ] Fix: the label under a deep peak is cut off in a short figure [tex-package.md: The label under a deep peak]

## Agreed

- [ ] One macro that draws the trace, output unchanged; it comes before the next two [tex-package.md: One macro that draws the trace]
- [ ] `\irspectrum` reads `.SPA` and `.jdx` files itself, with ranges in the call [tex-package.md: Reading the instrument file]
- [ ] `peaks=auto` in the call [tex-package.md: Automatic peaks in the call]
- [ ] Upload to CTAN under the name `irspec`, in time for TeX Live 2027 [tex-package.md: The CTAN upload]
- [ ] The window, step 2: peaks, title and range, undo and redo, dropped files [gui.md: Step 2]
- [ ] The window, step 3: clean up with a live preview [gui.md: Step 3]
- [ ] The window, step 4: the Figure tab and Export [gui.md: Step 4]
- [ ] The window, later: Compare, controls for UV-Vis and GC, the Mac and Windows shells [gui.md: Later]
- [ ] Session kinds for MS and NMR spectra read from pictures, then TLC [plot-kinds.md: MS, NMR and TLC as session kinds]
- [ ] A JCAMP-DX writer and a command that builds the release folder of a spectra collection [collection.md: A JCAMP-DX writer; The dataset command]
- [ ] Preview: several spectra in one drawing, the real picture, gas files without a manifest entry [commands.md: Preview]
- [ ] `irspec edit ... restore` for a removed spectrum [commands.md: Restoring a removed spectrum]

## The author decides

- [ ] The frame's padding was measured to the tick labels, 0.65 bp off; correcting it moves every IR figure [plot-kinds.md: The frame's padding]
- [ ] R's PDF and SVG labels stand about 1.8 bp too high: three ways to correct it [plot-kinds.md: Label height in R]

## Small, or not checked

- [ ] The x ticks of a cropped chromatogram differ from TeX's [plot-kinds.md: Tick step of a cropped chromatogram]
- [ ] `--json` for the single-file tools, and the absorbance note in the session's object [commands.md: JSON from the single-file tools]
- [ ] Look at the Braille preview in a real terminal [commands.md: Braille dots]

## Ideas: not agreed, ask the author before building

- [ ] Band areas and normalisation in `irspec process` [commands.md: Band areas and normalisation]
- [ ] Format descriptions for Kaitai [collection.md: Format descriptions]
