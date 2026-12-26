# Process an IR spectrum

`irspec process` makes a separate copy of each spectrum. It applies only the
corrections you request. To compare fits, start each trial from the same input
and choose a fresh output directory.

## Try a constant offset

Suppose the trace is flat between 2700 and 2500 cm⁻¹. Use that interval to
measure the background.

```
irspec process sample.csv --baseline offset --flat-windows 2700-2500 --out trial1 --plot --json
```

Look in `trial1/` for three files.

- `sample_processed.csv` contains the corrected samples in the original order
  and units.
- `sample_processed.json` records the input SHA-256, irspec version, axis,
  operations, settings, measurements and warnings. For this run,
  `operations[0].offset` is the median absorbance in the chosen interval.
- `sample_processed.svg` shows the original trace with the fitted baseline
  above the processed trace. Both panels use %T. The caption lists the
  corrections and their settings. Only `--plot` needs Matplotlib.

Check that the baseline follows the background across the spectrum. If it
crosses a broad band, the correction may remove part of that band. Compare
the band shapes and read the warnings before using the result.

## Put the correction in the figure

`irspec process` is for trying things out. Once a correction suits, store it in the
session's `manifest.json`, and `irspec session` applies it before it picks peaks and draws.

```
irspec edit DIR sample set process.baseline=offset process.baseline.flat_windows=2700-2500 --build auto
irspec edit DIR sample set process.baseline=asls process.baseline.lam=1e5 process.smooth=9
irspec edit DIR sample unset process.smooth
irspec edit DIR sample unset process
```

| Key | Value |
|---|---|
| `process.despike` | `on`; settings `.window` (5) and `.threshold` (8) |
| `process.baseline` | `offset`, `anchors` or `asls`; settings `.flat_windows` (`3900-3700,2700-2500`), `.anchors` (`660,1850,2600`), `.lam`, `.p` |
| `process.smooth` | the window in samples; setting `.order` (3) |
| `process.depth_warn` | the threshold for `IR_BAND_DEPTH_CHANGE` (0.02) |

- **Same result.** The session corrects the plain trace, from 650 cm⁻¹ up. It gives what
  `irspec process plain/sample_plain.csv` gives with the same settings, to the four decimals of
  the CSV. Run on the `.SPA` itself, `irspec process` also fits the noise below 650 cm⁻¹, so an
  AsLS baseline and the diagnostics differ.
- **Raw files stay raw.** The corrected trace is a file of its own, `plain/NAME_corrected.csv`.
  The figure reads it. After `unset` the file stays on disk, unused.
- **Pictures keep their name.** `session --formats` and `irspec plot` write `NAME.png` with or
  without a correction, so a report that links it shows the figure as it is now. The new picture
  replaces the old one: copy the raw one first if you want both.
- **The caption says so.** It ends with a sentence naming the corrections. `title` in the
  manifest is not touched.
- **Stored peaks keep their wavenumbers.** The first session stores its automatic peaks, so
  they are still there when you add a correction. `edit` works out their label heights again on
  the corrected trace, and on the raw one after `unset process`. A label height you typed by
  hand is replaced too (`--json` lists the old ones). When automatic picking would find other
  peaks, `edit` prints a note and the session warns with `IR_STORED_PEAKS`. `peak auto` picks
  again, and replaces hand edits. If you edit `process` in a text editor, the labels keep their
  heights.
- **Errors come first.** `edit` tries the correction on the spectrum and writes nothing when it
  cannot be made. A session with a bad `process` stops and names the entry.
- **Warnings** go to standard error, and with `--json` into the spectrum's `process` object.
- **Look before you build.** `irspec preview DIR/SPA/sample.SPA` shows the corrected trace;
  `--json --points` gives the samples, raw and corrected.

## Inputs and units

Give one or more files before the options. Without `--out`, each result goes
beside its input. Existing files are never overwritten. Use separate directories
for inputs with the same stem. This command does not touch the session's `manifest.json`.
With no correction flags, the command copies a CSV byte for byte or writes
the unaltered samples from an OMNIC `.SPA` file to CSV.

Use a plain, comma-separated CSV with two columns. Wavenumbers in cm⁻¹ must
increase or decrease strictly. The header `wavenumber,intensity` means %T.
Use `wavenumber,absorbance` for absorbance or supply `--axis absorbance`.
The SPA reader estimates the axis from the signal. Check `axis` in the record
and use `--axis transmittance` or `--axis absorbance` to override it.

All corrections work in absorbance. Transmittance must be positive for the
conversion `A = -log10(%T / 100)`. Subtracting a baseline in A is equivalent
to dividing by its fractional transmittance. The result converts back with
`%T = 100 × 10^(-A)`. Negative absorbance and values above 100 %T are preserved.
Absorbance inputs stay in absorbance in the CSV. **When reusing a corrected
absorbance CSV, pass `--axis absorbance`** because the output header uses
the generic column name `intensity`.

## Choose a baseline

Only `--baseline` requests a fit. Each method has its own settings.

**Offset** subtracts one median over all samples in the selected windows.
Overlaps count once. The defaults in cm⁻¹ are `3900-3700,2700-2500,1850-1800`.
They avoid the diamond ATR region around 1900–2300 cm⁻¹ and the CO₂ region
around 2300–2400 cm⁻¹. Inspect the trace for water vapour lines and sample
bands before using these intervals. Use `--flat-windows` to replace the whole
list. At least one sample must lie in the selected windows.

**Anchors** suit a curved background when you can identify band-free points.

```
irspec process sample.csv --baseline anchors --anchors 660,1850,2600,3900 --out trial2 --plot
```

Choose at least two distinct wavenumbers within the measured range. A plain CSV
often starts a little above 650 (650.858), so 650 is refused; the error names the
spectrum's range and each anchor outside it. The fit
uses linear interpolation to read the absorbance between samples, then a
shape-preserving cubic (PCHIP) through the anchors. Beyond the outer anchors
the baseline stays at the nearest anchor height. Place anchors outside an
inverted band to preserve it.

**Asymmetric least squares (AsLS)** fits a smooth background by penalising
second differences and giving less weight to points above the fit for small
`p`. This example uses the defaults.

```
irspec process sample.csv --baseline asls --lam 1e6 --p 0.01 --out trial3 --plot --json
```

Increasing `--lam` makes the baseline stiffer. It must be positive. Reducing
`--p` gives peaks above the fit less influence. It must lie strictly between
0 and 1. The penalty uses sample indices, so check the fit again if the
sampling interval changes.

## Remove spikes or smooth a trace

```
irspec process sample.csv --despike --smooth 9 --out trial4 --json
```

The order is always despiking, baseline subtraction, then smoothing. Omitted
steps are skipped.

- `--despike` looks for a jump and an immediate return in the first differences.
  Each difference is compared with a local median over five differences.
  The threshold is eight median absolute deviations by default. Set it with
  `--spike-threshold N`. Only flagged points are replaced, using the mean of
  their neighbours in absorbance. The command reports the replacement count
  in the terminal or as `count` in the despike operation.
- `--smooth N` applies a cubic Savitzky–Golay filter over **N samples**.
  Choose an odd number from 5 up to the number of samples. Check narrow
  bands for changes in depth or extra minima alongside them.

## Read the diagnostics

`--json` prints a single object on standard output. Its `spectra` array holds
the [per-file records](schema.md#irspec-process) in input order. Warnings also
go to standard error. The command still writes the files if it warns.

The guard measures band prominence in absorbance. It uses the larger of
0.0001 absorbance units and 1% of the strongest raw prominence as the
tolerance. Only bands above that tolerance count.

| Diagnostic | What to check |
|---|---|
| `IR_STORED_PEAKS` | Sessions only: the stored peaks are not the ones automatic picking finds on the corrected trace. Keep them, or run `irspec edit DIR FILE peak auto`. |
| `IR_WINDOW_BAND` | A raw band falls in an offset window. The fit still uses that window. Choose a flatter interval and rerun. |
| `IR_NEW_MINIMA` | The final trace has extra %T minima. Compare the plots and try different anchors or a shorter smoothing window. |
| `IR_BAND_DEPTH_CHANGE` | The correction changed the depth of an existing band by more than `--depth-warn` (default 0.02 absorbance units; `0` turns it off). The message and the record name each band, its wavenumber and its change. A negative change is a shallower band: the baseline may have cut into it (AsLS with a small `--lam`, anchors under a band) or smoothing may have flattened it. Check the plot, then use a stiffer baseline, anchors on flat stretches or a shorter smoothing window. |
| `IR_WORSE_OVERSHOOT` | The corrected maximum is higher than the raw one, in %T for either axis (`raw_max` and `corrected_max` in the record; the text quotes both), and above 100 %T: the result sits farther above 100 %T than the input did. Anchors placed on a lifted stretch of a spectrum do this. Move the anchors to the flat parts or use another method. A flat baseline lifted towards 100 %T does not warn. |

`new_minima` counts minima without a raw match within two samples. Each raw
band can match once. `max_depth_change` is the largest absolute change in
prominence, counting a missing band as zero depth. Check this value even when
`new_minima` is zero, since a correction can weaken an existing band.

### Band depth changes

`IR_BAND_DEPTH_CHANGE` warns when a correction changes the depth (the prominence in
absorbance) of a band that the input already had by more than a threshold. A band that
the correction removes counts as a change of its whole depth. A band that only exists
afterwards is `IR_NEW_MINIMA`'s business and is not counted here, so this warning can be
silent while `max_depth_change` is large. The threshold is 0.02 absorbance units. Set
another with `--depth-warn ABS`; `--depth-warn 0` turns the warning off, and a negative or
non-finite value is refused. The record keeps `max_depth_change` either way.

```
irspec process sample.csv --baseline asls --depth-warn 0.01 --out trial5 --json
```

The warning text and the record list each band beyond the threshold: its wavenumber, its
depth before and after, and the change (negative means shallower), largest change first.
The text shows at most five bands; the `bands` list of the warning object has all of them.
The record's `depth_warn` holds the threshold used. As a guide, 0.0083 (anchors on a
broad band) and 0.0135 (a lifted band) stay below the default, while 0.0693 (an AsLS
fit that made an O-H band shallower) is well above it. Whether a change matters depends
on the band, so compare the plots before you trust either number.

## Preview a fit in Python

The fitting function returns a curve without changing the input. This example
uses a synthetic band in absorbance. A viewer can draw `baseline` alongside
`y` and save the settings before applying the correction.

```python
import json
import numpy as np
from irspec.processing import apply_baseline, baseline_settings, estimate_baseline

x = np.arange(4000., 649., -1)
y = 0.08 + 0.3 * np.exp(-0.5 * ((x - 1200) / 15)**2)
params = baseline_settings("anchors", anchors=[900, 1500])
baseline = estimate_baseline(x, y, "anchors", params)
print(json.dumps(params))
corrected = apply_baseline(y, baseline)
```
