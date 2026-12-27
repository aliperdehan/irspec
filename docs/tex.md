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
| `trough tick` | `3` | IR with bands down: length of the leader between a trough and its label, in units of the y axis. irspec writes a shorter one where it hung the labels again for a cropped y axis. |
| `up tick` | `6pt` | Height of the tick above a band. |
| `up room` | `auto` | Room above the highest data for the labels: the tick, a 1.5 pt gap, a four-digit label and 4 pt. Give a length to change it. An explicit `ymax` or `enlarge y limits` replaces it. |
| `up pad` | `0.1` | With no `ymin`, the gap kept below the lowest data point, as a fraction of the data's range. `0` puts the trace on the frame. An explicit `ymin` or `enlarge y limits` replaces it. |

## Panel layout of stacks and comparisons

`\irspectrumstack`, `\irspectrumcompare` and `\labstack` arrange their panels with `layout`:

- `stack`: one under another, sharing the x axis. This is what every stack drew before 0.7.12.
- `side`: in one row, each panel with its own y axis. `grid`: two columns.
- `auto` (the default): stack on a tall frame, side by side on a wide one. The frame is the
  line width (`\linewidth`) over the page text height (`\textheight`). At least `side ratio`
  (default 1.1: slides, landscape pages) puts two or three panels in a row and four in a 2 x 2
  grid. At least `grid ratio` (default 0.9, near-square pages) makes a grid for four panels only.
  Below that, and for any other count, the panels stack. A portrait A4 page is about 0.7, so a
  report keeps its stacked panels; a 4:3 slide is about 1.1 and a landscape page 1.5.

```latex
\irspectrumcompare[layout=stack]{a.csv}{b.csv}{ylabel={%T}}{ylabel={%T}}{}{}{Forced stack.}
\irspectrumstack[layout=grid,width=6cm]{...}{Four panels in two columns.}
```

| Key | Default | Effect |
| --- | --- | --- |
| `layout` | `auto` | `auto`, `stack`, `side` or `grid`. |
| `side ratio`, `grid ratio` | `1.1`, `0.9` | The `auto` thresholds on line width over text height. |
| `panel sep` | `1.5cm` | Space for one column of y labels (and, under the bottom row, for its x labels). A side or grid panel's plot rectangle is (line width minus columns times this) over columns wide. |
| `stack sep` | `8pt` | Space between panels that stand one above another. |
| `panel ratio` | `0.65` | A side or grid panel is no taller than this times its width. |
| `narrow panel` | `6cm` | A side or grid panel narrower than this gets `\scriptsize` tick labels and, for the `ir` kind, a tick every 1000 cm⁻¹, so a slide's labels do not run together. |

`width`, `height`, `xsize` and `ysize` in the call replace the automatic sizes in every layout.
All of these keys also work in `\irspecsetup{...}`, which sets the default for the rest of the
document (`\irspecsetup{layout=stack}` turns the automatic choice off). `auto` applies to every
kind that is drawn as a stack, `\chromatogramstack` included.
A stack inside the `landscape` environment swaps the page's width and height, so `auto` puts
its panels side by side there. `\irspectrumoverlay` is one axis, and `\irspectrumpage` divides its panels over pages: both
ignore `layout`. The panels of a row or grid have their own y scales and tick labels; the x
labels sit under the bottom row.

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
