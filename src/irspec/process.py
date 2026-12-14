"""Process IR spectra without changing the original files."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import struct
import sys

import numpy as np

from . import __version__, processing as ir, spa_tool

ABS = "Absorbance"
TRANS = "Transmittance %"


def _read(path, data, override):
    if path.suffix.lower() == ".spa":
        x, y = ir.spectrum(*spa_tool.read_spa(path))
        axis = spa_tool.axis_of(y, x >= 650 if x.max() >= 650 else None)
    elif path.suffix.lower() == ".csv":
        rows = csv.reader(io.StringIO(data.decode("utf-8-sig")))
        header = [s.strip().lower() for s in next(rows, [])]
        if len(header) != 2 or header[0] != "wavenumber":
            raise ValueError("expected a plain wavenumber,intensity CSV")
        axis = {"intensity": TRANS, "transmittance": TRANS, "transmittance %": TRANS,
                "%t": TRANS, "absorbance": ABS}.get(header[1])
        if not axis and not override:
            raise ValueError("unknown intensity column, specify --axis")
        pairs = [tuple(map(float, row)) for row in rows if row]
        if not pairs or any(len(pair) != 2 for pair in pairs):
            raise ValueError("expected two columns of spectrum data")
        x, y = ir.spectrum(*zip(*pairs))
    else:
        raise ValueError("expected a plain CSV or an SPA file")
    return x, y, override or axis


def _correct(x, raw, args):
    y = raw
    base = None
    operations = []
    windows = []
    if args.despike:
        params = {"window": 5, "threshold": args.spike_threshold}
        y, count = ir.despike(y, **params)
        operations.append({"operation": "despike", "params": params, "count": count})
    if args.baseline:
        params = args.settings
        base = ir.estimate_baseline(x, y, args.baseline, params)
        op = {"operation": "baseline", "method": args.baseline, "params": params,
              "baseline_min": float(base.min()), "baseline_max": float(base.max())}
        if args.baseline == "offset":
            op["offset"] = float(base[0])
            windows = params["flat_windows"]
        y = ir.apply_baseline(y, base)
        operations.append(op)
    if args.smooth is not None:
        params = {"window": args.smooth, "order": 3}
        y = ir.smooth(y, **params)
        operations.append({"operation": "smooth", "params": params})
    return y, base, operations, ir.check_bands(raw, y, x, windows, args.depth_warn)


def _csv(x, y):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["wavenumber", "intensity"])
    writer.writerows(zip(x, y))
    return buf.getvalue().encode("utf-8")


def _write(outputs):
    """Create only new files. Roll back this set on a collision or write error."""
    created = []
    try:
        for path, content in outputs.items():
            with path.open("xb") as f:
                created.append(path)
                f.write(content)
    except OSError:
        for path in created:
            path.unlink()
        raise


def _caption(operations):
    notes = []
    for op in operations:
        params = op["params"]
        if op["operation"] == "baseline":
            detail = ", ".join(f"{k}={v}" for k, v in params.items())
            notes.append(f"baseline-corrected: {op['method']}, {detail}")
        elif op["operation"] == "despike":
            notes.append(f"despiked ({op['count']} replaced, {params['threshold']:g} MADs)")
        elif op["operation"] == "smooth":
            notes.append(f"Savitzky-Golay smoothing ({params['window']} points, order {params['order']})")
    return ". ".join(notes) or "Unchanged spectrum"


def _transmittance(absorbance):
    with np.errstate(over="raise", invalid="raise"):
        return 100 * 10**(-absorbance)


def _max_transmittance(axis, values):
    """The highest %T of a spectrum, whatever its axis (the lowest absorbance is the highest %T)."""
    if axis == TRANS:
        return float(values.max())
    return float(_transmittance(values.min()))


def _overshoot(raw_max, corrected_max):
    """IR_WORSE_OVERSHOOT: the result ends farther above 100 %T than the input was.

    Both maxima are in %T. A correction that lifts a spectrum towards 100 %T is expected,
    so the corrected maximum must be above the raw one and above 100 %T."""
    if not (corrected_max > raw_max + 1e-9 * max(1., abs(raw_max))
            and corrected_max > 100 * (1 + 1e-9)):
        return None
    return {"id": "IR_WORSE_OVERSHOOT",
            "text": f"The corrected maximum ({corrected_max:.4g} %T) is higher than the "
                    f"raw maximum ({raw_max:.4g} %T): the result is farther above 100 %T "
                    "than the input. Check the baseline anchors or windows against the "
                    "original trace."}


def process_file(path, args):
    data = path.read_bytes()
    x, original, axis = _read(path, data, args.axis)
    folder = args.out or path.parent
    stem = path.stem + "_processed"
    output = folder / (stem + ".csv")
    manifest = folder / (stem + ".json")
    record = {"kind": "ir", "file": path.as_posix(), "axis": axis,
              "sha256": hashlib.sha256(data).hexdigest(), "version": __version__,
              "csv": output.as_posix(), "manifest": manifest.as_posix(),
              "operations": [], "warnings": [], "new_minima": 0, "max_depth_change": 0.,
              "depth_warn": args.depth_warn,
              "raw_max": _max_transmittance(axis, original)}
    record["corrected_max"] = record["raw_max"]
    if args.baseline or args.despike or args.smooth is not None:
        if axis == TRANS and np.any(original <= 0):
            raise ValueError("transmittance must be positive for conversion to absorbance")
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            raw = -np.log10(original / 100) if axis == TRANS else original
            corrected, base, operations, diagnostics = _correct(x, raw, args)
            y = corrected
            if axis == TRANS:
                # Keep every untouched sample exact through the log round trip.
                changed = corrected != raw
                y = original.copy()
                y[changed] = _transmittance(corrected[changed])
        record.update(operations=operations, **diagnostics)
        record["corrected_max"] = _max_transmittance(axis, y)
        overshoot = _overshoot(record["raw_max"], record["corrected_max"])
        if overshoot:
            record["warnings"].append(overshoot)
        content = _csv(x, y)
    else:
        y, base = original, None
        content = data if path.suffix.lower() == ".csv" else _csv(x, original)

    outputs = {output: content}
    if args.plot:
        from .mpl import processing_svg
        plot = folder / (stem + ".svg")
        record.update(plot=plot.as_posix(), caption=_caption(record["operations"]))
        outputs[plot] = processing_svg(
            x, original if axis == TRANS else _transmittance(original),
            y if axis == TRANS else _transmittance(y),
            None if base is None else _transmittance(base), record["caption"])
    outputs[manifest] = (json.dumps(record, indent=2, allow_nan=False) + "\n").encode()
    folder.mkdir(parents=True, exist_ok=True)
    _write(outputs)
    return record


def _windows(value):
    try:
        return [list(map(float, pair.split("-"))) for pair in value.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("expected flat windows a-b,c-d") from None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
        epilog="With no correction flags, copy the spectrum unchanged. Creates "
               "NAME_processed.csv and NAME_processed.json in the input folder or --out.")
    ap.add_argument("files", type=Path, nargs="+", metavar="FILE", help="plain CSV or OMNIC SPA")
    ap.add_argument("--axis", type=str.lower, choices=("absorbance", "transmittance"),
                    help="override the axis (intensity means %%T in a plain CSV)")
    ap.add_argument("--baseline", choices=("anchors", "asls", "offset"),
                    help="subtract this baseline in absorbance and restore the input units")
    ap.add_argument("--anchors", type=lambda s: list(map(float, s.split(","))),
                    help="PCHIP anchor wavenumbers, e.g. 650,1850,2600,3900")
    ap.add_argument("--lam", type=float, help=f"AsLS smoothness (default {ir.DEFAULT_LAM:g})")
    ap.add_argument("--p", type=float, help=f"AsLS asymmetry (default {ir.DEFAULT_P:g})")
    ap.add_argument("--flat-windows", type=_windows, metavar="A-B,C-D",
                    help="offset median ranges in cm^-1 (default 3900-3700,2700-2500,1850-1800)")
    ap.add_argument("--despike", action="store_true",
                    help="replace isolated spikes before baseline fitting (five differences)")
    ap.add_argument("--spike-threshold", type=float, metavar="N",
                    help="threshold in median absolute deviations for --despike (default 8)")
    ap.add_argument("--depth-warn", type=float, metavar="ABS", default=ir.DEFAULT_DEPTH_WARN,
                    help="warn (IR_BAND_DEPTH_CHANGE) when a correction changes the depth of an "
                         f"existing band by more than ABS absorbance units (default "
                         f"{ir.DEFAULT_DEPTH_WARN:g}; 0 turns the warning off)")
    ap.add_argument("--smooth", type=int, metavar="N",
                    help="smooth last with an odd Savitzky-Golay window of at least 5 (order 3)")
    ap.add_argument("--plot", action="store_true",
                    help="show the original, fitted baseline and result in a captioned SVG "
                         "(requires matplotlib)")
    ap.add_argument("--out", type=Path, metavar="DIR", help="write new files here")
    ap.add_argument("--json", action="store_true", help="print the records and diagnostics as JSON")
    args = ap.parse_args(argv)
    if args.spike_threshold is None:
        args.spike_threshold = 8.
    elif not args.despike:
        ap.error("--spike-threshold requires --despike")
    if not (np.isfinite(args.depth_warn) and args.depth_warn >= 0):
        ap.error("--depth-warn must be zero or a positive number")
    args.axis = {"absorbance": ABS, "transmittance": TRANS}.get(args.axis)
    options = {k: vars(args)[k] for k in ("anchors", "lam", "p", "flat_windows")
               if vars(args)[k] is not None}
    if options and not args.baseline:
        ap.error("baseline settings require --baseline")
    try:
        if args.baseline:
            args.settings = ir.baseline_settings(args.baseline, **options)
    except ValueError as exc:
        ap.error(str(exc))
    records = []
    for path in args.files:
        try:
            record = process_file(path, args)
        except FileExistsError as exc:
            ap.exit(1, f"irspec process: {exc.filename} already exists, choose another --out\n")
        except (ValueError, OSError, csv.Error, struct.error, FloatingPointError) as exc:
            ap.exit(1, f"irspec process: {path}: {exc}\n")
        records.append(record)
        for warning in record["warnings"]:
            print(f"{path}: {warning['id']}: {warning['text']}", file=sys.stderr)
        if not args.json:
            print(record["csv"], record["manifest"])
            if args.plot:
                print(record["plot"])
            if args.despike:
                print(f"Spikes replaced: {record['operations'][0]['count']}")
    if args.json:
        print(json.dumps({"kind": "ir", "spectra": records}, allow_nan=False))
