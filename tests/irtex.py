"""Shared helpers for the tests that compile small irspec figures with LuaLaTeX."""
import math
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLE = ROOT / 'tex' / 'irspec.sty'


def trace_csv():
    """Two Gaussian bands, 0.5 at 1700 and 0.3 at 1100 cm-1, on a flat zero line."""
    rows = ['wavenumber,intensity']
    x = 4000.0
    while x >= 650:
        y = 0.5 * math.exp(-((x - 1700) / 25) ** 2) + 0.3 * math.exp(-((x - 1100) / 20) ** 2)
        rows.append(f'{x:.1f},{y:.4f}')
        x -= 5
    return '\n'.join(rows) + '\n'


def build(case, call, folder, preamble='', documentclass=r'\documentclass[a4paper]{article}',
          setup=r'\irspecsetup{furniture=false,captions=bare,captionskip=4pt}', keep_style=False,
          pagestyle=r'\pagestyle{empty}'):
    """Compile `call` in a document that loads the repository's irspec.sty; return the PDF path.

    `case` is the TestCase (it skips when LuaLaTeX lacks a package and checks the exit code)."""
    folder = Path(folder)
    if not keep_style:
        shutil.copyfile(STYLE, folder / 'irspec.sty')
    (folder / 'trace.csv').write_text(trace_csv(), encoding='utf-8')
    (folder / 'figure.tex').write_text(
        documentclass + '\n' + preamble + '\n\\usepackage{irspec}\n' + setup +
        '\n' + pagestyle + '\n\\begin{document}\n' + call + '\n\\end{document}\n',
        encoding='utf-8')
    result = subprocess.run(['lualatex', '-interaction=nonstopmode', '-halt-on-error',
                             'figure.tex'], cwd=folder, capture_output=True,
                            encoding='utf-8', errors='replace', timeout=180)
    if result.returncode != 0 and 'not found' in result.stdout:
        case.skipTest('LuaLaTeX lacks a package: ' + result.stdout[-300:])
    case.assertEqual(result.returncode, 0, result.stdout[-2000:])
    return folder / 'figure.pdf'


def traces(pdf_path):
    """Per page, the trace curves (long polylines) as (stroking colour, top, bottom, x0, x1)."""
    import pdfplumber
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            found = []
            for c in page.curves + page.lines:
                if len(c.get('pts') or []) > 100:
                    colour = c.get('stroking_color')
                    colour = tuple(colour) if isinstance(colour, (list, tuple)) else (colour,)
                    found.append((colour, c['top'], c['bottom'], c['x0'], c['x1']))
            pages.append(found)
    return pages


def frames(pdf_path):
    """Per page, the largest rectangle (the axis box) as (top, bottom, x0, x1)."""
    import pdfplumber
    out = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            r = max(page.rects, key=lambda r: (r['x1'] - r['x0']) * (r['bottom'] - r['top']))
            out.append((r['top'], r['bottom'], r['x0'], r['x1']))
    return out
