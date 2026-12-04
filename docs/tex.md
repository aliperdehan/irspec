# Numbered captions in irspec.sty

Set both caption skips together or adjust either one in `\irspecsetup`.

| Key | Effect |
| --- | --- |
| `captionskip` | Sets both skips. The default is `0.3\baselineskip`. |
| `caption above skip` | Sets the skip above the caption. It starts at the shared value. |
| `caption below skip` | Sets the skip below the caption. It starts at the shared value. |
| `caption style` | Passes options to the `caption` package after irspec sets the skips. |

For 10 pt above a numbered caption and 0 pt below, use
`\irspecsetup{caption above skip=10pt,caption below skip=0pt}`.
A subsequent `captionskip` sets both again. `caption style={belowskip=0pt}`
takes precedence over either way of setting the lower skip.
