# Commands: editing, JSON, preview, processing

True as of irspec 0.7.20 (2026-12-26). How to use them: README.md, `docs/process.md`; every key: `docs/schema.md`.

## Principles, for every command

1. **The command line is the one place where irspec can do something.** The preview, a GUI and an AI agent are clients of
   the same commands. Every command that reads or changes something works without a terminal and without prompting (a
   question is an option) and exits non-zero on failure, with the reason on stderr.
2. **Raw data is never overwritten.** Anything derived lives in a separate file and can be made again.
3. **One implementation per algorithm, unless TeX forces a second.** Then a test compares the two on every sample file, and
   the test is shown to fail when one of them is broken.

## What holds

- `irspec edit` changes `manifest.json` and nothing else, in one step, and the same command twice leaves the same file.
  Rebuilding the figure is asked for with `--build`: the command is used in scripts and on machines without TeX.
- `"peaks": []` means "no peaks"; a missing key means "pick them". So `peak clear` survives the next session.
- `remove` moves the spectrum's file to `removed/`, which a session does not read. Nothing is deleted.
- With `--json`, stdout holds one object and progress goes to stderr. A build that fails after the work was done still
  prints the object. Every object names its plot `kind`; absent in a file means `ir`.
- The preview is read-only and not interactive: editing is done by commands, clicking belongs to the GUI. It uses the standard
  library only and draws from the same objects as the figure, never from a second computation. Its `--help` says what it
  cannot show: fonts, exact label places, tick spacing.
- Corrections in `irspec process` are asked for one by one and computed in absorbance. A flexible baseline can remove part
  of a broad band such as an O-H stretch and a stiff one can leave a slope, so the plot shows both curves.
- The manifest's `process` key puts a correction into the figure. `session`, `preview` and `edit` correct the plain trace
  (650 cm⁻¹ and up, since the noise of an `.SPA` below that spoils a fit) with `processing.py`, as `irspec process` does.
  The result is a separate `plain/NAME_corrected.csv`: `edit` reads a reference spectrum from `plain/`, so overwriting
  that file would correct it twice. Pictures are not raw data: they keep the name `NAME.png`, so a report's link never goes
  stale (the author, 2026-12-26), and `corrected` in `figures.json` tells the backends to drop the suffix.
- Stored peaks win over a correction: nothing records which were picked and which were placed by hand. Changing `process`
  keeps their wavenumbers and works out their label heights again (the author, 2026-12-26); a note says when automatic
  picking would differ, and `peak auto` is the way to pick again.
- `edit` stores every setting of a step, defaults included: a later default does not change an old figure.

## Open

### Restoring a removed spectrum
Not built. `restore` would move the file back from `removed/` and put its entry back into the manifest.

### Preview: several spectra, pictures, gas files
Not built. `--stack` draws several spectra. `--image` shows the exported picture in terminals with the kitty or iTerm2
protocol; detect the protocol, never assume it. A QUANT-IR file without a manifest entry needs `peak_a` or `cl`, as in a
session: irspec never invents a path length.

### JSON from the single-file tools
Not built. `spa`, `jdx`, `digitize`, `a2t`, `corr`, `vspd`, `vqud`, `gc` and `calibrate` print text only, and a script can
already read their files. The session's object has the warnings of a correction (`process`), but the note about
absorbance is only on stderr.

### Braille dots on a real terminal
Not verified. The tests pin the characters, not how a given terminal draws them.

### Band areas and normalisation
Idea. Left out when the corrections were built; nobody has asked for them since.

## Refused for now

- Fitting overlapping bands (deconvolution): fitted components are estimates of a model, not proof of separate vibrations.
  If a course asks for it: a separate command on absorbance, with the fit statistics printed.
- Reading quantum-chemistry output. If ever needed: an overlay of a two-column file of frequency and intensity.
- Naming functional groups or identifying a compound. `irspec corr` is a lookup table.
