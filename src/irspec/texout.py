"""TeX output: turn a list of Figure into something LaTeX can build.

Two writers, for the two ways a spectrum PDF gets made:

  render_md(figures)   the peer-share Markdown for pdfmd.
  render_tex(figures)  a complete .tex for plain lualatex.

Both load irspec.sty. write_style supplies it if the project has no copy.
"""
import sys
from importlib import resources
from pathlib import Path

from .filenames import document_path
from . import fonts, kinds, spa_tool
from .figure import Figure
from .tex_link import STYLE


def _block(f, esc=spa_tool.latex_escape) -> str:
    if not isinstance(f, Figure):          # a compare.Comparison
        return f.tex_block(esc)
    kind = kinds.get(f.kind)
    if kind.tex_block:
        return kind.function("tex_block")(f)
    # TeX tokenises each input line before expanding commands. Change the
    # comment character's catcode on a preceding line, scoped to this figure,
    # so the literal filename reaches the file reader unchanged.
    prefix = "\\begingroup\\catcode`\\%=12\n" if "%" in f.csv else ""
    suffix = "\\endgroup\n" if prefix else ""
    opts = f"width={f.width},height={f.height}"
    for key in ("ymin", "ymax", "xmin", "xmax"):   # pgfplots' own keys: the call narrows the axis
        if getattr(f, key) is not None:
            opts += f",{key}={getattr(f, key)}"
    if f.leader is not None:
        opts += f",trough tick={f.leader:.3g}"
    if kind.macro == "labplot":   # the generic plot takes its axis labels from the kind
        ylabel = "" if f.axis == kind.y_label else f",ylabel={{{esc(f.axis)}}}"
        return (prefix + "\\labplot\n"
                f"  [kind={kind.name},{opts}{ylabel}]\n"
                f"  {{{document_path(f.csv)}}}\n"
                f"  {{{f.peaklist()}}}\n"
                f"  {{{esc(f.title)}}}\n"
                "\\clearpage\n" + suffix)
    return (prefix + f"\\{kind.macro}\n"
            f"  [{opts}]\n"
            f"  {{{document_path(f.csv)}}}\n"
            f"  {{{esc(f.axis)}}}\n"
            f"  {{{f.peaklist()}}}\n"
            f"  {{{esc(f.title)}}}\n"
            "\\clearpage\n" + suffix)


def tex_calls(figures) -> str:
    """Only the calls that draw the figures, for a document of one's own."""
    return "".join(_block(f).replace("\\clearpage\n", "") for f in figures)


def render_md(figures) -> str:
    body = ["\\begin{landscape}"] + [_block(f) for f in figures] + ["\\end{landscape}"]
    return spa_tool.MD_FRONTMATTER + "\n" + "\n".join(body) + "\n"


# Match the fonts, language and spacing of the peer-share Markdown build.
_TEX_PREAMBLE = r"""\usepackage{amsmath,amssymb}
\usepackage{unicode-math}
\defaultfontfeatures{Scale=MatchLowercase}
\defaultfontfeatures[\rmfamily]{Ligatures=TeX,Scale=1}
\IfFontExistsTF{STIX Two Text}{\setmainfont{STIX Two Text}}{\IfFileExists{irspec-fonts/STIXTwoText-Regular.ttf}{\setmainfont{STIXTwoText-Regular.ttf}[Path=irspec-fonts/,ItalicFont=STIXTwoText-Italic.ttf]}{}}
\IfFontExistsTF{STIX Two Math}{\setmathfont{STIX Two Math}}{\IfFileExists{irspec-fonts/STIXTwoMath-Regular.ttf}{\setmathfont{STIXTwoMath-Regular.ttf}[Path=irspec-fonts/]}{}}
\usepackage{microtype}
\setlength{\emergencystretch}{3em}
\usepackage[bidi=basic,shorthands=off,british]{babel}
\usepackage{selnolig}"""


def render_tex(figures, bundled_fonts=False) -> str:
    """`bundled_fonts` skips the installed STIX Two and loads the copies in
    irspec-fonts/ (what happens anyway on a machine without STIX Two)."""
    preamble = _TEX_PREAMBLE
    if bundled_fonts:
        preamble = (preamble.replace("\\IfFontExistsTF{STIX Two Text}", "\\IfFontExistsTF{No Such Font Text}")
                            .replace("\\IfFontExistsTF{STIX Two Math}", "\\IfFontExistsTF{No Such Font Math}"))
    body = ["\\begin{landscape}"] + [_block(f) for f in figures] + ["\\end{landscape}"]
    return (
        f"% Build with lualatex. Keep {STYLE} next to this file.\n"
        "\\documentclass[12pt,a4paper]{article}\n"
        "\\usepackage[margin=0.6in]{geometry}\n"
        + preamble + "\n"
        + spa_tool.TEX_SETUP + "\n"
        "\\begin{document}\n"
        + "\n".join(body) + "\n"
        "\\end{document}\n")


def write_style(folder, *, with_fonts=False):
    """Supply the bundled style when absent and the fallback fonts for plain TeX."""
    contents = resources.files("irspec").joinpath("data", STYLE).read_bytes()
    target = Path(folder) / STYLE
    try:
        # Exclusive creation also refuses a dangling symlink.
        style = target.open("xb")
    except FileExistsError:
        if target.is_symlink() or not target.is_file() or target.read_bytes() != contents:
            print(f"Leaving {target} untouched. Delete it to let irspec write a fresh copy.",
                  file=sys.stderr)
    else:
        with style:
            style.write(contents)
    if with_fonts:
        fonts.copy_to(folder)
