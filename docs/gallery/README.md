# Gallery images

The pictures in the top-level README. Each is a PNG made from a PDF that irspec drew
(irspec 0.6.6, `irspec.sty` in a LuaLaTeX document), quantised to 64 colours to keep the
folder small.

| File | Drawn with | Data |
|---|---|---|
| `ir-compare.png` | `\irspectrumcompare` | the author's own ATR-IR scans of *trans*-cinnamaldehyde and cinnamyl alcohol |
| `ir-overlay.png` | `\irspectrumoverlay` | the author's own crude-product and reagent scans, plus one shifted copy (synthetic) |
| `nmr-1h.png`, `nmr-13c-inset.png`, `ms.png` | `irspec spectrum`, `kind=ms` | synthetic pictures made by a script |
| `gc-stack.png` | `\chromatogramstack` | synthetic chromatograms |
| `gel.png` | `irspec gel` | a synthetic gel image |
| `uvvis.png`, `titration.png` | the `uvvis` kind, the `titration` kind | synthetic curves |
| `calibration.png` | `\irspeccalibration` | invented standards |

The synthetic sources and the scripts that make them are in the
[nulabreport repository](https://github.com/aliperdehan/nulabreport) (`examples/tex/`,
`docs/figures/make_figures.py`), where the same figures appear in context. The only
real data are the author's own scans. No third party's spectrum or data is shown.
