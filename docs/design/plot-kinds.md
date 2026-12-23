# Plot kinds

True as of irspec 0.7.18 (2026-12-24). The registry is `src/irspec/kinds.py`; the measured numbers are in `layout.py`.

## What holds

- A kind is one entry in the registry: its columns, axis, frame, ticks, folders, TeX macro and the functions that process,
  load and pick. A new kind is an entry there, never a copy of `session.py`. Session kinds today: `ir`, `uvvis`, `gc`. The
  TeX style also draws `titration`, `ms`, `nmr` and `calibration`.
- A tool that takes a file and gives a file (`spectrum`, `tlc`, `gel`, `scan`, `palleros`) is not a kind.
- A kind's reader is plain Python with numpy and scipy (`olefile` for the Shimadzu files). A format that needs a vendor's
  library is not added.
- The TeX keys are copied into the registry word for word, never worked out from the geometry: the keys are what TeX is
  told, the geometry is measured on what it draws.
- UV-Vis and GC scale y on the data inside the x window; IR scales it on everything, because its TeX figure does.
- A chromatogram with `crop` gives two figures, the full run first (`"full": false` drops it), and its TeX block equals that
  of `irspec gc batch`, byte for byte. Compound names are in `compounds`, because `peaks` keeps its shape.
- UV-Vis files with a transmittance spectrum, with several spectra, or from another instrument are untested: no such file
  exists here, and an instrument file is never invented.

## Open

### MS, NMR and TLC as session kinds
Not built. `irspec spectrum` and `irspec tlc` turn pictures into data one file at a time. As kinds, a session files them,
draws them and writes them into the report. NMR labels hang like a fan, which the matplotlib and R drawings refuse with a
message; the TeX style draws them. One kind at a time, TLC last.

### The frame's padding
Not decided. The numbers 0.0985 and 0.0017 were fitted to the centres of the tick labels, which sit 0.65 bp below their
ticks. Measured to the ticks, TeX's frame ends exactly at the top of the data and 0.100 of the range below it. Correcting it
moves the frame of every IR drawing made without TeX by 0.65 bp at each edge.

### Label height in R's PDF and SVG
Not decided. In R's `pdf` and `svg` output the bottom line of a UV-Vis or GC label stands 3.10 bp above its place, against
1.29 in TeX: the cairo devices round the height of text to whole points. SVG with real text, PNG and TIFF are right within
0.1. Ways out: take the sizes from the font file (which leaves 0.9 bp), subtract a measured shift per format, or draw the PDF
another way.

### Tick step of a cropped chromatogram
Not built. On a crop from 2.6 to 9.6 minutes TeX labels every 0.2 and irspec's own rule every 0.5, in the preview and in the
drawings without TeX. TeX's step depends on the width that the y labels leave.
