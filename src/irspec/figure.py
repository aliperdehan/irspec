"""The renderer-neutral description of one spectrum figure.

Every output backend (TeX, later matplotlib and R) takes a list of Figure and
knows nothing about OMNIC, JCAMP-DX or digitised pictures: a figure is a plain
CSV of the house shape ("wavenumber,intensity", comma, dot decimal, clipped
at 650 cm-1), a y-axis label, peaks, a title and a few size knobs.

The on-disk form is a manifest entry (the JSON that `ir_organize` already keeps
beside a session): {"file"|"csv", "title", "peaks", "axis", "ymin", "ymax",
"xmin", "xmax", "width", "height"}. `Figure.from_entry` / `to_entry` are the two directions.

`figures.json` (write_figures / read_figures) is the same list written beside a
session's manifest, after the run, with every `csv` relative to that file's own
folder: the one file a backend (matplotlib, R, anything else) needs. Text in it
(`title`, `axis`) is plain, never LaTeX-escaped; the TeX writer escapes at
render time. `width` and `height` are TeX lengths and mean nothing outside TeX:
other backends take their own size.
"""
import json
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from . import kinds

SPEC_VERSION = 1
KIND = kinds.DEFAULT.name       # the plot kind an entry without `kind` has (docs/schema.md, kinds.py)
FIGURES_NAME = "figures.json"   # what `session` writes and every backend reads


@dataclass
class Figure:
    csv: str                       # the plain CSV, relative to the document that uses it
    title: str
    axis: str = "Transmittance %"  # y-axis label; Transmittance % or Absorbance
    peaks: List[Tuple[float, float]] = field(default_factory=list)  # (wavenumber, label_y)
    ymin: Optional[float] = None   # None: let the plotting backend choose
    ymax: Optional[float] = None   # top of the y axis (the frame goes a hair above), else the data's
    xmin: Optional[float] = None   # wavenumber limits, else 650 and 4000
    xmax: Optional[float] = None
    width: str = r"\linewidth"
    height: str = "6.8in"
    kind: str = KIND               # kinds.py; written only when it is not the default
    apex: List[float] = field(default_factory=list)   # labels above the band: the trace's height
    #                                                   at each peak, same order (written when set)

    names: Optional[List[str]] = None  # named peaks, same order as peaks/apex (GC)
    restrict_y: Optional[bool] = None  # clamp data above ymax (GC)
    leader: Optional[float] = None     # IR: the length of a label's leader in y units, else 3; set
    #                                    with labels hung again in a frame cut in y (layout.hang_labels)
    corrected: Optional[bool] = None   # csv is session's plain/NAME_corrected.csv ("process")

    def peaklist(self) -> str:
        """The TeX peak argument. Labels hanging below the band (IR, `trough`): wavenumber/label_y
        pairs, one decimal each (identical to spa_peaks.format_peaklist). Labels above it (`apex`):
        x/apex_y/label_y/{} (an empty name prints x), as nulabreport's vspd_tool.py peaks writes it."""
        kind = kinds.get(self.kind)
        if kind.peaklist:
            return kind.function("peaklist")(self)
        if kind.labels == "apex":
            return ",".join(f"{x:g}/{round(a, 4):g}/{round(ly, 4):g}/{{}}"
                            for (x, ly), a in zip(self.peaks, self.apex))
        digits = 1 if self.leader is None else 3
        return ",".join(f"{x:.1f}/{ly:.{digits}f}" for x, ly in self.peaks)

    @classmethod
    def from_entry(cls, entry: dict) -> "Figure":
        """A manifest entry that names its plain CSV (`csv`), carries its axis
        label and peaks as [wavenumber, label_y] pairs."""
        kind = kinds.of(entry).name   # ValueError for a kind this irspec does not know
        try:
            csv = entry["csv"]
        except KeyError:
            raise ValueError("manifest entry has no 'csv' (the plain CSV to plot)")
        peaks = [(float(p[0]), float(p[1])) for p in entry.get("peaks", [])]
        kw = {k: entry[k] for k in ("axis", "ymin", "ymax", "xmin", "xmax", "width", "height",
                                                  "names", "restrict_y", "leader", "corrected")
              if k in entry}
        apex = [float(a) for a in entry.get("apex", [])]
        return cls(csv=csv, title=entry.get("title", ""), peaks=peaks, kind=kind, apex=apex, **kw)

    def to_entry(self) -> dict:
        d = {"spec": SPEC_VERSION, "csv": self.csv, "title": self.title,
             "axis": self.axis, "peaks": [[x, ly] for x, ly in self.peaks]}
        for k in ("ymin", "ymax", "xmin", "xmax"):
            if getattr(self, k) is not None:
                d[k] = getattr(self, k)
        if self.width != r"\linewidth":
            d["width"] = self.width
        if self.height != "6.8in":
            d["height"] = self.height
        if self.kind != KIND:
            d["kind"] = self.kind
        for key in ("names", "restrict_y", "leader", "corrected"):
            if getattr(self, key) is not None:
                d[key] = getattr(self, key)
        if self.apex:
            d["apex"] = list(self.apex)
        return d

    @classmethod
    def from_organize_result(cls, r: dict, folder: str, kind: str = KIND) -> "Figure":
        """From one `ir_organize` result dict (keys plain_path, axis_md,
        peaklist, title, ymin), so a session folder's figures can be rendered
        by any backend. `kind` is the manifest entry's (the result does not carry it)."""
        import os
        peaks = []
        for item in r.get("peaklist", "").split(","):
            if item.strip():
                x, ly = item.split("/")
                peaks.append((float(x), float(ly)))
        return cls(csv=Path(os.path.relpath(r["plain_path"], folder)).as_posix(), title=r["title"],
                   axis=r["axis_md"], peaks=r.get("peaks", peaks), ymin=r["ymin"], ymax=r.get("ymax"),
                   xmin=r.get("xmin"), xmax=r.get("xmax"), kind=kind, apex=list(r.get("apex", [])),
                   names=r.get("names"), restrict_y=r.get("restrict_y"), leader=r.get("leader"),
                   corrected=True if r.get("process") else None)


def write_figures(figures, path) -> str:
    """Write `figures` as a JSON list of entries (spec SPEC_VERSION)."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump([fig.to_entry() for fig in figures], f, indent=2, ensure_ascii=False)
        f.write("\n")
    return str(path)


def read_figures(path):
    """(figures, folder): the Figures in a figures.json, and the folder their
    `csv` paths are relative to (the JSON's own)."""
    path = os.fspath(path)
    with open(path, encoding="utf-8") as f:
        entries = json.load(f)
    if not isinstance(entries, list):
        raise ValueError(f"{path}: expected a JSON list of figures")
    for e in entries:
        if e.get("spec", SPEC_VERSION) != SPEC_VERSION:
            raise ValueError(f"{path}: figure spec {e.get('spec')} is not the one this irspec "
                             f"reads ({SPEC_VERSION})")
    return [Figure.from_entry(e) for e in entries], os.path.dirname(os.path.abspath(path))
