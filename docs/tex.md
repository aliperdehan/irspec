# Numbered captions in irspec.sty

Set these keys in `\irspecsetup{...}` in the preamble or document body,
or as options to `\usepackage[...]{irspec}`. The style uses the LaTeX key
interface introduced in June 2022.

## Spacing

| Key | Effect |
| --- | --- |
| `captionskip` | Sets both skips. The default is `0.3\baselineskip`. |
| `caption above skip` | Sets the skip above the caption. It starts at the shared value. |
| `caption below skip` | Sets the skip below the caption. It starts at the shared value. |

For 10 pt above a numbered caption and 0 pt below, use
`\irspecsetup{caption above skip=10pt,caption below skip=0pt}`.
A subsequent `captionskip` sets both again. `caption style={belowskip=0pt}`
takes precedence over either way of setting the lower skip.

## Caption look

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
