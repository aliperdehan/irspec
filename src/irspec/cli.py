"""The `irspec` command: one entry point over the tools.

    irspec session DIR      a folder of spectra -> CSVs, peaks, figure PDF
    irspec export PDF ...   PNG/TIFF/SVG pictures from a figure PDF
    irspec plot DIR ...     the figures drawn by matplotlib or R, no TeX needed
    irspec edit DIR ...     change or show manifest.json (set/unset a key, peak add/remove, move, remove, show)
    irspec process FILE...  optional IR despiking, baseline correction and smoothing
    irspec preview FILE     one spectrum drawn as text, with its peaks
    irspec gui DIR          the folder's spectra in a window of the browser
    irspec spa ...          OMNIC .SPA -> CSVs, peaks, legacy plots   (spa_tool)
    irspec jdx ...          JCAMP-DX -> CSVs                          (jdx_tool)
    irspec peaks ...        peak-pick a .SPA, .jdx or CSV             (spa_peaks)
    irspec digitize ...     a spectrum published as a picture -> CSVs (ir_digitize)
    irspec palleros ...     Palleros PDF pages and figure crops -> PNGs (palleros_figs)
    irspec a2t ...          Absorbance <-> %Transmittance             (absorbance_to_transmittance)
    irspec absorptivity ... QUANT-IR absorptivity -> Absorbance       (absorptivity_to_absorbance)
    irspec corr ...         Pearson r between spectra                 (ir_corr)
    irspec vspd ...         Shimadzu UV-Vis .vspd -> CSV, stored picks (vspd_tool)
    irspec vqud ...         Shimadzu UV-Vis quantitation tables -> CSVs (vqud_tool)
    irspec calibrate ...    fit calibration standards -> CSVs and a TeX call
    irspec gc ...           Thermo Xcalibur .RAW (GC) -> CSVs, crop, baseline, peak areas (gc_tool)
    irspec spectrum ...      digitize MS and NMR spectrum pictures into CSVs, peak tables and TeX calls (spectrum_digitize)
    irspec tlc ...      turn TLC plate images or PDF pages into black-line contour PNGs (tlc_contour)
    irspec gel ...      measure synthetic or photographed gels, calibrate band masses and write labelled figures (gel_tool)
    irspec scan ...      straighten and clean page photos into PNGs and size-budgeted JPEGs (scan_clean)
    irspec tex link      make irspec.sty available to TeX through TEXMFHOME

`session` is the command most people want; the others are its steps, for when
one step is all that is needed (`irspec jdx convert X.jdx`). Each takes its
own --help.
"""
import importlib
import sys

from . import __version__

COMMANDS = {
    "session": "session",
    "export": "export",
    "plot": "plot",
    "edit": "edit",
    "process": "process",
    "preview": "preview",
    "gui": "gui",
    "spa": "spa_tool",
    "jdx": "jdx_tool",
    "peaks": "spa_peaks",
    "digitize": "ir_digitize",
    "palleros": "palleros_figs",
    "a2t": "absorbance_to_transmittance",
    "absorptivity": "absorptivity_to_absorbance",
    "corr": "ir_corr",
    "vspd": "vspd_tool",
    "vqud": "vqud_tool",
    "calibrate": "calibrate",
    "gc": "gc_tool",
    "scan": "scan_clean",
    "gel": "gel_tool",
    "tlc": "tlc_contour",
    "spectrum": "spectrum_digitize",
    "tex": "tex_link",
}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return
    if argv[0] in ("-V", "--version"):
        print(f"irspec {__version__}")
        return
    cmd = argv[0]
    if cmd not in COMMANDS:
        sys.exit(f"irspec: unknown command {cmd!r}; choose from: {', '.join(COMMANDS)}")
    mod = importlib.import_module(f"irspec.{COMMANDS[cmd]}")
    sys.argv = [f"irspec {cmd}", *argv[1:]]
    mod.main()


if __name__ == "__main__":
    main()
