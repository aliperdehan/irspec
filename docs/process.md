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

## Inputs and units

Give one or more files before the options. Without `--out`, each result goes
beside its input. Existing files are never overwritten. Use separate directories
for inputs with the same stem. The session's `manifest.json` stays unchanged.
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
| `IR_WINDOW_BAND` | A raw band falls in an offset window. The fit still uses that window. Choose a flatter interval and rerun. |
| `IR_NEW_MINIMA` | The final trace has extra %T minima. Compare the plots and try different anchors or a shorter smoothing window. |
| `IR_WORSE_OVERSHOOT` | The corrected maximum is higher than the raw one, in %T for either axis (`raw_max` and `corrected_max` in the record; the text quotes both), and above 100 %T: the result sits farther above 100 %T than the input did. Anchors placed on a lifted stretch of a spectrum do this. Move the anchors to the flat parts or use another method. A flat baseline lifted towards 100 %T does not warn. |

`new_minima` counts minima without a raw match within two samples. Each raw
band can match once. `max_depth_change` is the largest absolute change in
prominence, counting a missing band as zero depth. Check this value even when
`new_minima` is zero, since a correction can weaken an existing band.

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
