#!/usr/bin/env python3
"""Build the irspec TDS archive in a caller-selected build directory."""

import argparse
import os
import runpy
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
STYLE = Path("tex/latex/irspec/irspec.sty")
DOC = Path("doc/latex/irspec")


def build(output, engine):
    version = runpy.run_path(str(ROOT / "src/irspec/__init__.py"))["__version__"]
    filename = f"irspec-{version}.tds.zip"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="irspec-ctan-", dir=output) as temporary:
        stage = Path(temporary)
        tree = stage / "texmf"
        doc = tree / DOC
        doc.mkdir(parents=True)
        (tree / STYLE).parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tex/irspec.sty", tree / STYLE)
        for name in ("irspec.tex", "README.md"):
            shutil.copyfile(ROOT / "ctan" / name, doc / name)
        shutil.copyfile(ROOT / "LICENSE-LPPL-1.3c.txt", doc / "LICENSE-LPPL-1.3c.txt")

        env = {**os.environ, "TEXMFHOME": str(tree), "TEXINPUTS": os.pathsep}
        for variable, directory in (("TEXMFVAR", "var"), ("TEXMFCONFIG", "config"),
                                    ("TEXMFCACHE", "cache")):
            path = Path("tex-state") / directory
            (doc / path).mkdir(parents=True)
            env[variable] = str(path)
        result = subprocess.run(
            [engine, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
             "irspec.tex"],
            cwd=doc, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )
        if result.returncode:
            raise RuntimeError(f"{engine} could not build the manual:\n{result.stdout[-6000:]}")

        archive = stage / filename
        members = (STYLE, *(DOC / name for name in
                            ("irspec.pdf", "irspec.tex", "README.md", "LICENSE-LPPL-1.3c.txt")))
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
            for member in members:
                bundle.write(tree / member, member.as_posix())
        archive.replace(output / filename)
    return output / filename


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_directory", type=Path, help="directory for the TDS zip and scratch build")
    parser.add_argument("--engine", choices=("lualatex", "pdflatex"),
                        help="engine for the manual (default: LuaLaTeX, then pdfLaTeX)")
    args = parser.parse_args()
    engine = (shutil.which(args.engine) if args.engine else
              shutil.which("lualatex") or shutil.which("pdflatex"))
    if engine is None:
        parser.error(f"manual build needs {args.engine or 'lualatex or pdflatex'} on PATH")
    try:
        archive = build(args.build_directory.resolve(), engine)
    except (OSError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(archive)


if __name__ == "__main__":
    main()
