# irspec

irspec draws IR spectra, chromatograms, other laboratory plots and labelled
gel figures in LaTeX. It uses ordinary comma-separated data and explicit
peak positions. The Python command can prepare the CSV and peak lists.

## Installation

- From CTAN, install the package `irspec` with your TeX distribution's package
  manager when it becomes available. For a manual installation, unpack the TDS
  archive into a local TeX tree and refresh the file-name database if needed.
- From the Python distribution or checkout, run `irspec tex link` to expose the
  style in your personal TeX tree. `irspec tex link --status` shows the active copy.
- On Overleaf, upload `irspec.sty` beside your main document if the installed
  version is too old. A file in the project wins over the distribution copy.

Load it with `\usepackage{irspec}`. See `irspec.pdf` for examples and the
command and key reference. Build the manual source with `lualatex irspec.tex`
or `pdflatex irspec.tex` after making the bundled style visible to TeX.

## Requirements

LaTeX dated 2022-06-01 or later, PGF/TikZ and pgfplots with compatibility level
1.18, plus keyval, xcolor, etoolbox, graphicx, caption, eso-pic, iftex and float.
The core CSV plotting interface works with pdfLaTeX, XeLaTeX and LuaLaTeX.
Direct reading of instrument files is planned for LuaLaTeX. The optional pdfmd
picture cache uses LuaLaTeX and pdfmd.

## Licence and contact

The package (`irspec.sty`, `irspec.tex`, this `README.md` and the generated `irspec.pdf`)
is under the LaTeX Project Public License 1.3c or later, maintenance status `maintained`;
the text is in `LICENSE-LPPL-1.3c.txt`. The Python program in the irspec repository is
MIT. Report issues through the
[irspec repository](https://github.com/aliperdehan/irspec).
