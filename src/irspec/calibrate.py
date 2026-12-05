r"""Fit a concentration–absorbance calibration and print a LaTeX figure call.

Examples:
  irspec calibrate run_standard_summary.csv --unknowns run_sample_summary.csv
  irspec calibrate standards.csv --model ols --x Concentration --y Absorbance

Writes <prefix>_fit.csv (coefficients, R², size and residual standard error),
<prefix>_points.csv (standards and available replicate spread), and
<prefix>_unknowns.csv when unknowns have readings. The output includes a
\irspeccalibration call, the fit summary and unknown concentrations. Polynomial
inversion requires a unique root in the standards' concentration range.
"""
import argparse
import csv
import math
import os
import statistics
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
from numpy.polynomial import Polynomial

from .filenames import contained_path
from .spa_tool import latex_escape

MODELS = ("file", "ols", "zero", "wls", "poly")
WEIGHTS = ("1/y", "1/y^2", "1/x", "1/x^2")
DIRECTIONS = ("auto", "concentration", "absorbance")
STANDARD_SUMMARY = "_standard_summary.csv"
STANDARD_FULL = "_standard_full.csv"


@dataclass(frozen=True)
class Standards:
    block: str
    x_label: str
    y_label: str
    x: Tuple[float, ...]
    y: Tuple[float, ...]
    spread: Tuple[Optional[float], ...]


@dataclass(frozen=True)
class Fit:
    model: str
    curve: Polynomial
    r2: Optional[float]
    n: int
    rse: Optional[float]
    limits: Tuple[float, float]
    weights: Optional[str] = None
    file_direction: Optional[str] = None

    @property
    def coeffs(self):
        """Intercept first, then increasing powers of concentration."""
        return tuple(self.curve.convert().coef)

    def inverse(self, absorbance):
        curve = (self.curve - absorbance).trim()
        if curve.degree() == 0:
            return None, "no unique concentration for a constant model"
        roots = curve.roots()
        if self.model != "poly":
            return float(roots[0]), None
        lo, hi = self.limits
        tolerance = (hi - lo) * 1e-8
        in_range = []
        for root in sorted(roots, key=lambda r: r.real):
            if abs(root.imag) <= tolerance and lo - tolerance <= root.real <= hi + tolerance:
                x = float(np.clip(root.real, lo, hi))
                if not in_range or abs(x - in_range[-1]) > tolerance:
                    in_range.append(x)
        if len(in_range) == 1:
            return in_range[0], None
        if in_range:
            return None, "multiple roots in the standards' range"
        return None, "no root in the standards' range"


def number(value):
    return "" if value is None else format(value, ".15g")


def numeric(value, column):
    try:
        result = float(value)
    except (ValueError, TypeError):
        raise ValueError(f"{column}: expected a number, got {value!r}") from None
    if not math.isfinite(result):
        raise ValueError(f"{column}: expected a finite number, got {value!r}")
    return result


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        if not fields or len(fields) != len(set(fields)) or "" in fields:
            raise ValueError(f"{path}: expected a CSV header with distinct column names")
        return fields, list(reader)


def write_csv(path, fields, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        writer.writerows(rows)


def export_prefix(path):
    path = Path(path)
    for suffix in (STANDARD_SUMMARY, STANDARD_FULL):
        if path.name.endswith(suffix):
            return path.with_name(path.name[:-len(suffix)])
    return None


def suffixed(prefix, suffix):
    return Path(str(prefix) + suffix)


def standard_columns(fields, x, y):
    data_fields = [f for f in fields if f != "Block"]
    if len(data_fields) == 2:
        x = x or data_fields[0]
        y = y or data_fields[1]
    x = x or next((f for f in fields if f.startswith("Conc (")), None)
    y = y or next((f for f in fields if f.startswith("Absorbance (")), None)
    if x not in fields or y not in fields or x == y:
        raise ValueError("choose distinct concentration and absorbance columns with --x and --y")
    return x, y


def full_groups(rows, x):
    """Group replicates, using the exporter's block rule if Block is absent."""
    from .vqud_tool import add_blocks

    groups = {}
    for row in rows:
        key = (row.get("Block"), row["Group"])
        groups.setdefault(key, []).append(row)
    representatives = [next((r for r in g if r["Replicate"] == "Avg"), g[0])
                       for g in groups.values()]
    inferred = add_blocks([[None, None, None, r[x], None, None] for r in representatives])
    for ((block, group), replicates), row, tagged in zip(groups.items(), representatives, inferred):
        yield block or str(tagged[0]), group, row, replicates


def read_standards(path, x=None, y=None, block=None):
    fields, rows = read_csv(path)
    x, y = standard_columns(fields, x, y)
    curves = {}
    if {"Group", "Replicate"} <= set(fields):
        records = full_groups(rows, x)
    else:
        records = ((r.get("Block") or "1", r.get("Group"), r, []) for r in rows)
    prefix = export_prefix(path)
    spreads = {}
    if prefix is not None and Path(path).name.endswith(STANDARD_SUMMARY):
        full = suffixed(prefix, STANDARD_FULL)
        if full.is_file():
            full_fields, full_rows = read_csv(full)
            if {x, y, "Group", "Replicate"} <= set(full_fields):
                spreads = {(b, g): reps for b, g, _, reps in full_groups(full_rows, x)}
    for b, group, row, replicates in records:
        if not row[x]:  # An unassigned concentration is not a calibration standard.
            continue
        reps = [numeric(r[y], y) for r in (replicates or spreads.get((b, group), []))
                if r["Replicate"] != "Avg" and r[y]]
        response = (numeric(row[y], y) if row.get("Replicate") in (None, "Avg")
                    else statistics.mean(reps))
        spread = statistics.stdev(reps) if len(reps) >= 2 else None
        curves.setdefault(b, []).append((numeric(row[x], x), response, spread))
    if not curves:
        raise ValueError("no calibration standards with concentrations")
    selected = str(block) if block is not None else next(reversed(curves))
    if selected not in curves:
        raise ValueError(f"Block {selected!r} has no standards; available: {', '.join(curves)}")
    return Standards(selected, x, y, *map(tuple, zip(*curves[selected])))


def stored_coefficients(path, block):
    if path is None:
        raise ValueError("the file model needs a _calibration.csv; supply --calibration "
                         "or select --model ols")
    _, rows = read_csv(path)
    for row in rows:
        if row.get("Block", "1") == block and row.get("File K1") and row.get("File K0"):
            return numeric(row["File K1"], "File K1"), numeric(row["File K0"], "File K0")
    raise ValueError(f"Block {block} has no stored File K1 and File K0 in {path}; "
                     "select a block with stored coefficients or choose another model")


def fit(x, y, model, weights=None, degree=2, stored=None, file_direction="auto"):
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if model not in MODELS:
        raise ValueError(f"unknown calibration model {model!r}")
    if type(degree) is not int or degree < 1:
        raise ValueError("polynomial degree must be a positive integer")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("concentration and absorbance must be finite")
    if weights is not None and model != "wls":
        raise ValueError("weights apply only to the wls model")
    terms = degree + 1 if model == "poly" else (1 if model == "zero" else 2)
    required = max(2, terms)
    if np.unique(x).size < required:
        raise ValueError(f"{model} needs at least {required} distinct concentrations")
    w = np.ones_like(x)
    if model == "wls":
        if weights not in WEIGHTS:
            raise ValueError(f"wls needs weights: {', '.join(WEIGHTS)}")
        values = x if weights.startswith("1/x") else y
        if np.any(values == 0):
            raise ValueError(f"a zero value makes the {weights} weight undefined")
        if "^" not in weights and np.any(values < 0):
            raise ValueError(f"negative values give negative {weights} weights")
        w = 1 / (values**2 if "^" in weights else values)
        if not np.isfinite(w).all() or np.any(w <= 0):
            raise ValueError(f"{weights} must give positive, finite weights")
    direction = None
    if model == "file":
        if stored is None or file_direction not in DIRECTIONS:
            raise ValueError("file needs K1, K0 and a valid coefficient direction")
        k1, k0 = stored
        if file_direction == "auto":
            direct_error = np.linalg.norm(y - (k1 * x + k0))
            inverse_error = np.linalg.norm(y - (x - k0) / k1) if k1 else np.inf
            file_direction = "absorbance" if direct_error < inverse_error else "concentration"
        direction = file_direction
        if direction == "concentration":
            if not k1:
                raise ValueError("File K1 is zero, so concentration cannot be put on the x axis")
            curve = Polynomial([-k0 / k1, 1 / k1])
        else:
            curve = Polynomial([k0, k1])
    elif model == "zero":
        curve = Polynomial([0, np.dot(x, y) / np.dot(x, x)])
    elif np.ptp(y) == 0:
        curve = Polynomial([y[0]])
    else:
        curve, (_, rank, _, _) = Polynomial.fit(x, y, terms - 1, w=np.sqrt(w), full=True)
        if rank != terms:
            raise ValueError("standards do not determine a unique fit for this model")
    residual = y - curve(x)
    sse = np.dot(w, residual**2)
    total = np.dot(w, (y - np.average(y, weights=w))**2)
    # The file model evaluates a line fixed by the instrument, with two coefficients.
    # R² uses variation about the mean, including for the through-origin model.
    r2 = None if total == 0 else 1 - sse / total
    rse = math.sqrt(sse / (len(x) - terms)) if len(x) > terms else None
    return Fit(model, curve, r2, len(x), rse, (float(x.min()), float(x.max())),
               weights, direction)


def fit_export(standards, calibration=None, *, model="file", weights=None, degree=2,
               file_direction="auto"):
    stored = stored_coefficients(calibration, standards.block) if model == "file" else None
    return fit(standards.x, standards.y, model, weights, degree, stored, file_direction)


def read_unknowns(path, y):
    fields, rows = read_csv(path)
    if y not in fields:
        y = next((f for f in fields if f.startswith("Absorbance (")
                  or f.casefold() == "absorbance"), None)
    if y is None:
        raise ValueError(f"{path}: no absorbance column for the unknowns")
    return [(r.get("Sample Name") or r.get("Name") or r.get("Group") or f"Unknown {i}",
             numeric(r[y], y)) for i, r in enumerate(rows, 1) if r[y]]


def tex_call(result, standards, points, unknowns=None, *, caption="Calibration curve",
             equation=True, errorbars=False):
    coeffs = list(result.coeffs)
    if result.model == "poly":
        options = ["coeffs={" + ",".join(map(number, coeffs)) + "}"]
    else:
        options = [f"slope={number(coeffs[1] if len(coeffs) > 1 else 0)}",
                   f"intercept={number(coeffs[0])}"]
    if result.r2 is not None:
        options.append(f"r2={number(result.r2)}")
    options.extend([f"xlabel={{{latex_escape(standards.x_label)}}}",
                    f"ylabel={{{latex_escape(standards.y_label)}}}"])
    if unknowns is not None:
        options.append(f"unknowns={{{unknowns.as_posix()}}}")
    if not equation:
        options.append("equation=false")
    if errorbars:
        options.append("errorbars=true")
    call = (rf"\irspeccalibration[{','.join(options)}][H]"
            rf"{{{points.as_posix()}}}{{{latex_escape(caption)}}}")
    if "%" in points.as_posix() or (unknowns is not None and "%" in unknowns.as_posix()):
        call = "\\begingroup\\catcode`\\%=12\n" + call + "\n\\endgroup"
    return call


def write_outputs(prefix, standards, result, samples=()):
    fit_path = suffixed(prefix, "_fit.csv")
    points_path = suffixed(prefix, "_points.csv")
    unknowns_path = suffixed(prefix, "_unknowns.csv") if samples else None
    predictions = [(name, a, *result.inverse(a)) for name, a in samples]
    write_csv(fit_path, ("model", "coefficients", "r2", "n", "residual_standard_error",
                         "block", "weights", "file_direction"),
              [(result.model, ",".join(map(number, result.coeffs)), number(result.r2),
                result.n, number(result.rse), standards.block, result.weights,
                result.file_direction)])
    write_csv(points_path, ("concentration", "absorbance", "spread"),
              ((number(x), number(y), number(s))
               for x, y, s in zip(standards.x, standards.y, standards.spread)))
    if unknowns_path is not None:
        write_csv(unknowns_path, ("concentration", "absorbance", "name", "model", "status"),
                  ((number(x), number(a), name, result.model, status)
                   for name, a, x, status in predictions))
    return points_path, unknowns_path, predictions


def write_session(folder, entry, prefix, snippet):
    """Export one .vqud, evaluate the selected block and publish its report snippet."""
    from .session import must

    equation = entry["equation"]
    if type(equation) is not bool:
        raise ValueError("equation must be true or false")
    # Read this run's tables only. The instrument exporter omits files when
    # the input has no corresponding readings.
    with tempfile.TemporaryDirectory(dir=prefix.parent) as scratch:
        staged = Path(scratch) / prefix.name
        must("vqud_tool", [folder / entry["file"], staged], entry["file"])
        summary = suffixed(staged, STANDARD_SUMMARY)
        if not summary.is_file():
            raise ValueError("no standards table was exported")
        standards = read_standards(summary, block=entry.get("block"))
        calibration = suffixed(staged, "_calibration.csv")
        result = fit_export(standards, calibration if calibration.is_file() else None,
                            model=entry["model"], weights=entry.get("weights"),
                            degree=entry.get("degree", 2))
        sample_summary = suffixed(staged, "_sample_summary.csv")
        samples = (read_unknowns(sample_summary, standards.y_label)
                   if sample_summary.is_file() else [])
        points, unknowns, predictions = write_outputs(staged, standards, result, samples)
        points = (prefix.parent / points.name).relative_to(folder)
        unknowns = ((prefix.parent / unknowns.name).relative_to(folder)
                    if any(x is not None for _, _, x, _ in predictions) else None)
        call = tex_call(result, standards, points, unknowns, caption=entry["title"],
                        equation=equation)
        tables = [(p, contained_path(prefix.parent, p.name)) for p in staged.parent.iterdir()]
        staged_snippet = staged.parent / snippet.name
        staged_snippet.write_text(call + "\n", encoding="utf-8")
        for source, destination in tables:
            source.replace(destination)
        staged_snippet.replace(snippet)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="irspec calibrate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("standards", type=Path, help="vqud standard summary/full or two-column CSV")
    ap.add_argument("--x", help="concentration column name")
    ap.add_argument("--y", help="absorbance column name")
    ap.add_argument("--block", help="standards block to fit (default: last, one per figure)")
    ap.add_argument("--model", choices=MODELS, default="file",
                    help="stored instrument line (default), ordinary least squares, through "
                         "zero, weighted least squares or polynomial")
    ap.add_argument("--weights", choices=WEIGHTS, help="required for wls; denominators must be nonzero")
    ap.add_argument("--degree", type=int, default=2, help="polynomial degree (default: 2)")
    ap.add_argument("--calibration", type=Path,
                    help="instrument coefficients CSV for the file model (default: companion _calibration.csv)")
    ap.add_argument("--file-direction", choices=DIRECTIONS, default="auto",
                    help="dependent variable of stored K1/K0 (default: best match to standards)")
    ap.add_argument("--unknowns", type=Path, help="unknown sample CSV, e.g. vqud sample summary")
    ap.add_argument("--output", type=Path, help="output prefix (default: derived from standards filename)")
    args = ap.parse_args(argv)
    prefix = export_prefix(args.standards)
    calibration = args.calibration or (suffixed(prefix, "_calibration.csv") if prefix else None)
    output = args.output or prefix or args.standards.with_suffix("")
    try:
        standards = read_standards(args.standards, args.x, args.y, args.block)
        result = fit_export(standards, calibration, model=args.model, weights=args.weights,
                            degree=args.degree, file_direction=args.file_direction)
        samples = read_unknowns(args.unknowns, standards.y_label) if args.unknowns else []
        points, unknowns, predictions = write_outputs(output, standards, result, samples)
    except (OSError, ValueError, csv.Error) as err:
        ap.error(str(err))
    points = Path(os.path.relpath(points))
    unknowns = Path(os.path.relpath(unknowns)) if unknowns is not None else None
    if not any(x is not None for _, _, x, _ in predictions):
        unknowns = None
    print(tex_call(result, standards, points, unknowns))
    model = result.model
    if result.weights:
        model += f" ({result.weights})"
    if result.file_direction:
        model += f" (stored coefficients for {result.file_direction})"
    print(f"Block {standards.block}: {model} model over {result.n} standards. "
          f"R² {number(result.r2) or 'undefined'}; "
          f"residual standard error {number(result.rse) or 'undefined'}.")
    for name, _, concentration, reason in predictions:
        print(f"{name}: {reason or ('concentration ' + number(concentration))} ({result.model})")


if __name__ == "__main__":
    main()
