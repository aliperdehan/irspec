# Publishing a collection of spectra

True as of irspec 0.7.18 (2026-12-24). The publishing is the author's; irspec only makes the export cheap and correct.

## What was decided (2026-10-19)

- Zenodo holds the data, the PDF and the DOI; GitHub holds the source. Licences: CC0 for the spectra, CC-BY for the PDF.
- Own measurements only: nothing read off a textbook figure, nothing from NIST or SDBS. Those are cited.
- A student sample is often crude: the entry says so (crude, recrystallised, unverified).
- It starts small, with a handful of the best spectra, after the course has ended and the department has been asked.

## Open

### A JCAMP-DX writer
Not built. irspec reads `.jdx` files but writes none. `.SPA` is a closed format, so each spectrum is published as JCAMP-DX or
CSV beside it. Decide first which labels other readers expect, and test by writing, reading back and comparing.

### The dataset command
Not built. It builds the release folder: `raw/`, `jdx/`, `csv/`, a table of the spectra and a README. Per spectrum: compound,
CAS number, InChIKey, technique, instrument, resolution, scans, background, date, how the sample was made, melting point,
purity. The likely place for these is optional keys in the manifest, which do not change `SPEC_VERSION`.

### Format descriptions for Kaitai
Idea. Kaitai Struct has a public library of format descriptions from which parsers are generated. What `spa_tool.py` knows
about `.SPA` would translate almost line for line, and the same holds for the `.RAW` and `.vspd` readers. Look first whether a
description exists already. Only the author's own sample may be published, and nothing goes to another project without the
author's word.
