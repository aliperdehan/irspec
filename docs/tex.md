# Using irspec.sty

## Numbered captions

Set these keys in `\irspecsetup{...}` in the preamble or document body,
or as options to `\usepackage[...]{irspec}`. The style uses the LaTeX key
interface introduced in June 2022.

### Spacing

| Key | Effect |
| --- | --- |
| `captionskip` | Sets both skips. The default is `0.3\baselineskip`. |
| `caption above skip` | Sets the skip above the caption. It starts at the shared value. |
| `caption below skip` | Sets the skip below the caption. It starts at the shared value. |

For 10 pt above a numbered caption and 0 pt below, use
`\irspecsetup{caption above skip=10pt,caption below skip=0pt}`.
A subsequent `captionskip` sets both again. `caption style={belowskip=0pt}`
takes precedence over either way of setting the lower skip.

### Caption look

| Key | Default | Choices |
| --- | --- | --- |
| `caption look` | `report` | `report` selects footnote-size italics with a period after the label and centred text. `plain` selects normal size, upright text, a colon and centred text. |
| `caption size` | `footnotesize` | The `caption` package size names `tiny`, `scriptsize`, `footnotesize`, `small`, `normalsize`, `large`, `Large`, `LARGE`, `huge`, `Huge`, `smaller` and `larger`. Use `none` to keep the current size. |
| `caption shape` | `it` | `it` (italic), `up` (upright), `sl` (slanted) and `sc` (small caps). |
| `caption label separator` | `period` | Any declared `caption` package `labelsep`, including `colon`, `space` and `none`. |
| `caption justification` | `centering` | Any declared `caption` package justification, including `justified` and `raggedright`. A non-centred choice also applies to single-line captions. |
| `caption style` | empty | Raw `caption` package options. These apply after the spacing and look keys. |

A preset sets all four look keys. Put individual overrides after the preset.
Changing the preset also works for subsequent captions in the document body.
Both presets keep the document's font family and the current irspec skips.

## Absorbance spectra

The `ir` kind draws peak labels for %T, where bands point down: the label hangs
below the trough on a tick that rises to it. When the y label contains
"absorbance" (or with `band direction=up`), bands point up, so each entry
`x/band_y` means the **top of the band** and the label stands above it on a
short grey tick. The axis keeps room above its highest data for the labels, and
the y ticks are plain decimals (0, 0.05, 0.1) instead of pgfplots' `5 · 10^-2`
(a call's own `scaled y ticks=base 10:n` still wins).

```latex
\irspectrum[ymin=-0.03]{benzophenone_absorbance.csv}{Absorbance}{1653/0.075,1278/0.164}{...}
```

| Key | Default | Effect |
| --- | --- | --- |
| `band direction` | `auto` | `up`, `down` or `auto` (up when the y label contains "absorbance"). An overlay has one axis, so set it in the call. |
| `up tick` | `6pt` | Height of the tick above a band. |
| `up room` | `auto` | Room above the highest data for the labels: the tick, a 1.5 pt gap, a four-digit label and 4 pt. Give a length to change it. An explicit `ymax` or `enlarge y limits` replaces it. |
| `up pad` | `0.1` | With no `ymin`, the gap kept below the lowest data point, as a fraction of the data's range. `0` puts the trace on the frame. An explicit `ymin` or `enlarge y limits` replaces it. |

## Calibration figures

```latex
\irspeccalibration[keys][H]{standards.csv}{Calibration curve}
```

The first two CSV columns are concentration and absorbance. Their headings
supply the labels by default. The optional `spread` column gives a symmetric
error in absorbance units for each standard. The CSV from `irspec calibrate`
uses the sample standard deviation when a standard has at least two replicates.

| Key | Effect |
| --- | --- |
| `slope`, `intercept` | Supply both for a straight line in absorbance as a function of concentration. |
| `coeffs` | For a polynomial, supply a braced list in increasing power order, e.g. `coeffs={0.02,0.45,0.01}`. |
| `xlabel`, `ylabel` | Override the headings, including the units where needed. |
| `equation`, `r2` | The equation box is on by default. Supply `r2` to show R² in the box. Use `equation=false` to hide the box. |
| `digits`, `eqpos` | Use four decimal places and the `north west` corner by default. The other corners are `north east`, `south west` and `south east`. |
| `errorbars` | Defaults to `false`. Turn on with `errorbars=true` to draw `spread` where available. |
| `unknowns` | Optional CSV with a `concentration` column. Each filled value puts a hollow marker on the model curve with dashed guides to the axes. |

This is a single-plot kind and uses the shared plot dimensions, caption and
placement options. The generic form is
`\labplot[kind=calibration, …][H]{standards.csv}{}{Calibration curve}`.
Use Python to fit the standards and supply the coefficients to TeX. See the
[calibration workflow](../README.md#calibration-curves) for generated calls and session snippets.
