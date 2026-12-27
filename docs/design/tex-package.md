# The TeX package

True as of irspec 0.7.18 (2026-12-24). The keys are in `docs/tex.md`; the package's own manual is `ctan/irspec.tex`.

## What holds

- irspec owns every plot kind whole: the reader, the peak picking, the geometry and the TeX macro. nulabreport loads
  `irspec.sty` and passes keys on.
- As much logic as possible sits in TeX and Lua, so that the package works in plain `lualatex` and on Overleaf, without
  Python and without shell escape. Reading a binary file with Lua was tried on Overleaf and works.
- `tex/irspec.sty` and `src/irspec/data/irspec.sty` are identical (a test checks it).

## Open

### The label under a deep peak is cut off
Not fixed. With `height=1.5in` and a peak that reaches 18 %T, the label `1668.1` is drawn as `.1`: the frame cuts it at the
lower axis. Tried on a made-up spectrum on 2026-12-24; first reported from a slide on 2026-12-13. Until it is fixed, a
document sets `ymin` lower (`ymin=-25`). The absorbance panels already keep room for their labels (`up room`, `up pad`), and
the transmittance side needs the same below the lowest labelled peak. The `gc` and `nmr` kinds also set
`clip mode=individual`, which cuts only the trace; `ir` does not. An explicit `ymin` must keep winning, and figures whose
labels fit today must not change.

### Labels are lost when y is cropped
Not fixed. `label_y` is kept in %T and labels of close bands are staggered by 5 %T each, both for the whole axis. When `ymin` and
`ymax` leave a part of it, the stagger is as large as before in a smaller frame, so the last labels fall below it. Seen on
2026-12-27 with the published phenacetin, `xmin=1138 xmax=2144 ymin=28.1 ymax=88.1`: 1411.6, 1446.4, 1480.1 and 1505.2 are
missing, 1392.4 keeps only its line, and the label of 2018.1 stands under the upper axis although its band is above the
frame. A crop of x alone loses nothing. The plot of `irspec gui` places its labels anew and shows them all. One way: gap
and stagger as parts of the shown y range, worked out when the figure is drawn, and only for labels nobody placed by hand;
figures without a y range must not change.

### One macro that draws the trace
Not built. The line that adds the trace stands at four places in the style (the plot, the inset, the stacked panel, the
overlay panel), followed by the kind's peak macro. It becomes one macro, in the `\expanded` form, because pgfplots builds a
panel's plot late. The peaks stay a separate call: in the plain plot the integral curves are drawn in between. Nothing may
change in the output: compare the pages pixel by pixel for the single, inset, stacked, overlaid and compared figures.

### Reading the instrument file in the call
Not built. Decided with the author on 2026-10-17:

- `\irspectrum` stays the only macro. It looks at the file's ending: `.spa`, `.jdx` and `.dx` are read by Lua, anything else
  is a CSV as today, so old documents do not change.
- Lua reads the file, converts absorbance to %T, cuts the data to the window and writes `.irspec-cache/NAME.csv`, which the
  present drawing code reads. Lua draws nothing. JCAMP-DX: plain numbers only, compressed forms are refused with the message
  of `irspec jdx`. Gas files (QUANT-IR) stay in Python.
- `xmin` and `xmax` cut the data and the peak search; `ymin` and `ymax` set the frame. Without `ymin`, the room for the
  labels is computed as `suggest_bounds` in `spa_tool.py` does it.
- `irspec session` goes on writing `plain/`: the R script, `corr`, `peaks` and other programs read it.
- The Lua file lies beside the style (`tex/`, with its copy in `src/irspec/data/`); a test runs it with `texlua` and compares it with the Python reader.

Measured then: 20 lines of Lua read the sample `.SPA` (3734 points) in 0.02 s and agreed with Python to 5e-7. Check first:
opening a file relative to the document and writing the cache under TeX's default permissions.

### Automatic peaks in the call
Not built. The peak argument is a list, empty, or `auto`. `auto` ports `find_peaks_auto` and `assign_label_y` to Lua, with
the default settings only; tuning comes later. The reason for a second implementation: calling Python would need shell
escape. A test compares both on every sample and on about 200 random spectra. The chosen list is written to the log in the
form the call takes, so that it can be pasted back and frozen.

### The CTAN upload
Not built: the archive is (`scripts/build_ctan.py`), the upload is the author's to make. The name `irspec` was free on
2026-12-04; check again. After the upload, public macro names only gain additions.
