"""Opt-in IR corrections. All curves here are in absorbance."""
import numpy as np
from scipy import sparse
from scipy.interpolate import PchipInterpolator
from scipy.sparse.linalg import spsolve


DEFAULT_WINDOWS = ((3900, 3700), (2700, 2500), (1850, 1800))
DEFAULT_LAM = 1e6
DEFAULT_P = .01
DEFAULT_DEPTH_WARN = .02
DEFAULT_SPIKE_WINDOW = 5
DEFAULT_SPIKE_THRESHOLD = 8.
DEFAULT_SMOOTH_ORDER = 3
STEPS = ("despike", "baseline", "smooth")   # the order they are applied in
ABS = "Absorbance"
TRANS = "Transmittance %"


def baseline_settings(method, **options):
    """Return a fresh JSON-ready dict, including the effective defaults."""
    if method == "anchors":
        anchors = sorted(map(float, options.pop("anchors", [])))
        if (len(anchors) < 2 or not np.isfinite(anchors).all()
                or len(set(anchors)) != len(anchors)):
            raise ValueError("supply at least two distinct finite --anchors")
        settings = {"anchors": anchors}
    elif method == "asls":
        lam = float(options.pop("lam", DEFAULT_LAM))
        p = float(options.pop("p", DEFAULT_P))
        if not (np.isfinite(lam) and lam > 0 and 0 < p < 1):
            raise ValueError("--lam must be positive and finite and --p between 0 and 1")
        settings = {"lam": lam, "p": p}
    elif method == "offset":
        windows = [[float(a), float(b)] for a, b in options.pop("flat_windows", DEFAULT_WINDOWS)]
        if not windows or not np.isfinite(windows).all() or any(a == b for a, b in windows):
            raise ValueError("flat windows need two different finite endpoints")
        settings = {"flat_windows": windows}
    else:
        raise ValueError(f"unknown baseline method {method!r}")
    if options:
        raise ValueError(f"unexpected setting for {method}: {next(iter(options))}")
    return settings


def spectrum(x, y):
    """Check sample order without sorting the trace or changing its direction."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.ndim != 1 or x.shape != y.shape or x.size < 2 or not np.isfinite([x, y]).all():
        raise ValueError("expected at least two finite wavenumber and intensity pairs")
    if not (np.all(np.diff(x) > 0) or np.all(np.diff(x) < 0)):
        raise ValueError("wavenumbers must increase or decrease strictly")
    return x, y


def _asls(y, lam, p):
    """Asymmetric least squares with a second-difference penalty on sample indices."""
    n = len(y)
    if n < 3:
        raise ValueError("asls needs at least three points")
    d = sparse.diags([1., -2., 1.], [0, 1, 2], shape=(n - 2, n))
    penalty = lam * (d.T @ d).tocsc()
    weights = np.ones(n)
    for _ in range(50):
        base = spsolve(penalty + sparse.diags(weights), weights * y)
        updated = np.where(y > base, p, 1 - p)
        if np.array_equal(updated, weights):
            break
        weights = updated
    if not np.isfinite(base).all():
        raise ValueError("asls failed to fit a finite baseline")
    return base


def estimate_baseline(x, y, method, params):
    """Fit the background alone so a caller can preview it before subtraction."""
    x, y = spectrum(x, y)
    settings = baseline_settings(method, **params)
    if method == "asls":
        return _asls(y, **settings)
    if method == "anchors":
        anchors = settings["anchors"]
        low, high = float(x.min()), float(x.max())
        outside = [a for a in anchors if a < low or a > high]
        if outside:
            names = ", ".join(f"{a:g}" for a in outside)
            raise ValueError(
                f"anchors must lie within the sampled wavenumber range: the spectrum runs from "
                f"{low:g} to {high:g} cm^-1 and "
                f"{'anchor' if len(outside) == 1 else 'anchors'} {names} "
                f"{'is' if len(outside) == 1 else 'are'} outside it")
        if x[0] > x[-1]:
            heights = np.interp(anchors, x[::-1], y[::-1])
        else:
            heights = np.interp(anchors, x, y)
        # Extend the two end heights horizontally. Cubic extrapolation can
        # introduce a steep slope well away from the chosen anchors.
        curve = PchipInterpolator(anchors, heights, extrapolate=False)
        base = curve(x)
        base[x < anchors[0]] = heights[0]
        base[x > anchors[-1]] = heights[-1]
        return base

    selected = np.zeros(x.shape, dtype=bool)
    for a, b in settings["flat_windows"]:
        selected |= (min(a, b) <= x) & (x <= max(a, b))
    if not selected.any():
        raise ValueError("no samples in the flat windows, choose --flat-windows")
    return np.full_like(y, np.median(y[selected]))


def apply_baseline(y, baseline):
    """Subtract the fitted curve without modifying either input."""
    if np.shape(y) != np.shape(baseline):
        raise ValueError("baseline and trace must have the same shape")
    return np.subtract(y, baseline, dtype=float)


def _match_bands(before, after):
    """Match as many bands as possible, then minimise total sample displacement."""
    if not len(before) or not len(after):
        return []
    # Each processed peak has at most five candidate positions. A private
    # spare column lets it go unmatched at a cost greater than all real
    # matches combined. Sparse matching needs strictly positive costs.
    positions = {i: j for j, i in enumerate(before)}
    rows, cols, costs = [], [], []
    for row, i in enumerate(after):
        for shift in range(-2, 3):
            if i + shift in positions:
                rows.append(row)
                cols.append(positions[i + shift])
                costs.append(1 + abs(shift))
        rows.append(row)
        cols.append(len(before) + row)
        costs.append(3 * len(after) + 1)
    graph = sparse.csr_matrix((costs, (rows, cols)), shape=(len(after), len(before) + len(after)))
    matched = sparse.csgraph.min_weight_full_bipartite_matching(graph)
    return [(j, i) for i, j in zip(*matched) if j < len(before)]


def check_bands(raw, corrected, x, windows=(), depth_warn=DEFAULT_DEPTH_WARN):
    """Compare absorbance peaks (transmittance minima) before and after processing.

    `depth_warn` (absorbance units, 0 for never) is the change in the depth of an existing
    band, matched or gone, above which IR_BAND_DEPTH_CHANGE is raised. A band that only
    exists after processing is IR_NEW_MINIMA's business and does not count."""
    from scipy.signal import find_peaks

    before, props = find_peaks(raw, prominence=0)
    depths = props["prominences"]
    tolerance = max(.0001, .01 * float(depths.max(initial=0)))
    keep = depths > tolerance
    before, depths = before[keep], depths[keep]
    raw_depths = depths.copy()
    warnings = []
    for a, b in windows:
        if np.any((min(a, b) <= x[before]) & (x[before] <= max(a, b))):
            warnings.append({"id": "IR_WINDOW_BAND", "window": [float(a), float(b)],
                             "text": f"Flat window {a:g}-{b:g} cm^-1 contains a band."})

    after, props = find_peaks(corrected, prominence=tolerance)
    updated = props["prominences"]
    keep = updated > tolerance
    after, updated = after[keep], updated[keep]
    pairs = _match_bands(before, after)
    count = len(after) - len(pairs)
    # Compare unmatched peaks with zero on the missing side.
    change = 0.
    seen = []
    gone = set(range(len(before)))
    for j, i in pairs:
        change = max(change, abs(depths[j] - updated[i]))
        seen.append((float(x[before[j]]), float(depths[j]), float(updated[i])))
        gone.discard(j)
        depths[j] = updated[i] = 0.
    seen += [(float(x[before[j]]), float(raw_depths[j]), 0.) for j in sorted(gone)]
    change = max(change, depths.max(initial=0.), updated.max(initial=0.))
    if count:
        warnings.append({"id": "IR_NEW_MINIMA",
                         "text": f"New transmittance minima after processing: {count}. "
                                 "Check these against the original trace."})
    shifted = _depth_changes(seen, depth_warn)
    if shifted:
        warnings.append(_depth_warning(shifted, depth_warn))
    return {"prominence_tolerance": tolerance, "new_minima": count,
            "max_depth_change": float(change), "depth_warn": float(depth_warn),
            "warnings": warnings}


def _depth_changes(seen, threshold):
    """The existing bands (wavenumber, raw depth, processed depth) that changed by more than
    `threshold` absorbance units, largest change first. A threshold of 0 finds none."""
    if not threshold:
        return []
    found = [{"wavenumber": x, "raw_depth": a, "processed_depth": b, "change": b - a}
             for x, a, b in seen if abs(b - a) > threshold]
    return sorted(found, key=lambda band: -abs(band["change"]))


def _depth_warning(bands, threshold, shown=5):
    """IR_BAND_DEPTH_CHANGE: the id, the text and the bands (all of them) as data."""
    parts = [f"{b['wavenumber']:.1f} cm^-1 by {b['change']:+.4f} "
             f"({b['raw_depth']:.4f} to {b['processed_depth']:.4f})" for b in bands[:shown]]
    more = f" and {len(bands) - shown} more" if len(bands) > shown else ""
    return {"id": "IR_BAND_DEPTH_CHANGE", "threshold": float(threshold), "bands": bands,
            "text": f"The depth of {len(bands)} existing band(s) changed by more than "
                    f"{threshold:g} absorbance units (--depth-warn): " + "; ".join(parts)
                    + more + ". A negative change means a shallower band. Compare the "
                    "plots: the correction may have lifted or cut into the band."}


def despike(y, threshold=DEFAULT_SPIKE_THRESHOLD, window=DEFAULT_SPIKE_WINDOW):
    """Replace an isolated jump and return by the mean of its two neighbours."""
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("--spike-threshold must be positive and finite")
    y = np.asarray(y, float)
    diff = np.diff(y)
    # Each first difference has its own local median and MAD. Repeating
    # endpoints keeps the differences aligned with their sample pairs.
    neighbourhood = np.lib.stride_tricks.sliding_window_view(
        np.pad(diff, window // 2, mode="edge"), window)
    centre = np.median(neighbourhood, axis=1)
    mad = np.median(abs(neighbourhood - centre[:, None]), axis=1)
    residual = diff - centre
    # In exact flat regions the MAD is zero. Ignore round-off there.
    floor = 16 * np.finfo(float).eps * max(1., np.max(abs(y)))
    limit = np.maximum(threshold * mad, floor)
    up, down = residual > limit, residual < -limit
    spikes = (up[:-1] & down[1:]) | (down[:-1] & up[1:])
    result = y.copy()
    result[1:-1][spikes] = (y[:-2][spikes] + y[2:][spikes]) / 2
    return result, int(spikes.sum())


def smooth(y, window, order=DEFAULT_SMOOTH_ORDER):
    """Savitzky-Golay smoothing along the sampled trace."""
    from scipy.signal import savgol_filter

    if window % 2 == 0 or not order < window <= len(y):
        raise ValueError(f"--smooth needs an odd window above {order} and at most {len(y)}")
    return savgol_filter(y, window, order)


# -----------------------------------------------------------------------------
# All the steps together: `irspec process`, and the manifest's "process" key
# -----------------------------------------------------------------------------
def _whole(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value):
        raise ValueError(f"{what} needs a whole number, got {value!r}")
    return int(value)


def _step(spec, name, allowed):
    options = spec[name]
    if not isinstance(options, dict):
        raise ValueError(f"{name} must be an object of settings, got {options!r}")
    unknown = [k for k in options if k not in allowed]
    if unknown:
        raise ValueError(f"{name} has no setting {unknown[0]!r}; it takes {', '.join(allowed)}")
    return dict(options)


def process_settings(spec):
    """The manifest's "process" object, checked, with every default written out: a fresh dict
    holding the steps asked for, in the order they run, and "depth_warn"."""
    if not isinstance(spec, dict):
        raise ValueError(f"process must be an object, got {spec!r}")
    unknown = [k for k in spec if k not in (*STEPS, "depth_warn")]
    if unknown:
        raise ValueError(f"process has no key {unknown[0]!r}; it takes "
                         f"{', '.join(STEPS)}, depth_warn")
    out = {}
    try:
        if "despike" in spec:
            got = _step(spec, "despike", ("window", "threshold"))
            window = _whole(got.get("window", DEFAULT_SPIKE_WINDOW), "despike window")
            threshold = float(got.get("threshold", DEFAULT_SPIKE_THRESHOLD))
            if window < 3 or window % 2 == 0:
                raise ValueError("despike needs an odd window of at least 3")
            if not np.isfinite(threshold) or threshold <= 0:
                raise ValueError("the despike threshold must be positive and finite")
            out["despike"] = {"window": window, "threshold": threshold}
        if "baseline" in spec:
            got = _step(spec, "baseline", ("method", "flat_windows", "anchors", "lam", "p"))
            method = got.pop("method", None)
            if method is None:
                raise ValueError("baseline needs a method: offset, anchors or asls")
            out["baseline"] = {"method": method, **baseline_settings(method, **got)}
        if "smooth" in spec:
            got = _step(spec, "smooth", ("window", "order"))
            if "window" not in got:
                raise ValueError("smooth needs a window (a number of samples)")
            window = _whole(got["window"], "smooth window")
            order = _whole(got.get("order", DEFAULT_SMOOTH_ORDER), "smooth order")
            if order < 0 or window <= order or window % 2 == 0:
                raise ValueError(f"smooth needs an odd window above its order ({order})")
            out["smooth"] = {"window": window, "order": order}
        warn = float(spec.get("depth_warn", DEFAULT_DEPTH_WARN))
    except (TypeError, OverflowError) as err:
        raise ValueError(f"process has a setting of the wrong type ({err})") from err
    if not (np.isfinite(warn) and warn >= 0):
        raise ValueError("depth_warn must be zero or a positive number")
    out["depth_warn"] = warn
    return out


def suggested_anchors(x):
    """Where to begin with a baseline through points: the middles of the flat windows that lie in
    the spectrum. They are places to start from, not a fit."""
    middles = [(a + b) / 2 for a, b in DEFAULT_WINDOWS]
    return [m for m in middles if min(x) <= m <= max(x)]


def plain_words(record):
    """The warnings of a correction for someone who does not know the terms: one or two short
    sentences each. A warning unknown here keeps its own text."""
    out = []
    for w in record["warnings"]:
        if w["id"] == "IR_NEW_MINIMA":
            n = record["new_minima"]
            out.append("1 new dip came up. Check it against the original." if n == 1 else
                       f"{n} new dips came up. Check them against the original.")
        elif w["id"] == "IR_BAND_DEPTH_CHANGE":
            bands = w["bands"]
            if len(bands) == 1:
                how = "shallower" if bands[0]["change"] < 0 else "deeper"
                out.append(f"The band at {bands[0]['wavenumber']:.0f} became {how}. Compare it with the original.")
            else:
                at = [f"{b['wavenumber']:.0f}" for b in bands[:3]]
                out.append(f"{len(bands)} bands became deeper or shallower"
                           + (", most of all " if len(bands) > 3 else ": ")
                           + ", ".join(at[:-1]) + f" and {at[-1]}. Compare them with the original.")
        elif w["id"] == "IR_WORSE_OVERSHOOT":
            out.append(f"The trace now goes up to {record['corrected_max']:.0f} %T. Above 100 means that too "
                       "much was taken away there.")
        elif w["id"] == "IR_WINDOW_BAND":
            a, b = w["window"]
            out.append(f"There is a band between {a:g} and {b:g}, so the trace is not flat there. "
                       "Choose another stretch.")
        else:
            out.append(w["text"])
    return out


def entry_settings(entry):
    """process_settings of a manifest entry, or None when it asks for no correction."""
    if not entry or "process" not in entry:
        return None
    settings = process_settings(entry["process"])
    return settings if any(step in settings for step in STEPS) else None


def correct(x, raw, settings):
    """Run the steps in `settings` on an absorbance trace:
    (corrected, baseline or None, operations, diagnostics)."""
    y, base, operations, windows = raw, None, [], []
    if "despike" in settings:
        params = dict(settings["despike"])
        y, count = despike(y, **params)
        operations.append({"operation": "despike", "params": params, "count": count})
    if "baseline" in settings:
        params = dict(settings["baseline"])
        method = params.pop("method")
        base = estimate_baseline(x, y, method, params)
        op = {"operation": "baseline", "method": method, "params": params,
              "baseline_min": float(base.min()), "baseline_max": float(base.max())}
        if method == "offset":
            op["offset"] = float(base[0])
            windows = params["flat_windows"]
        y = apply_baseline(y, base)
        operations.append(op)
    if "smooth" in settings:
        params = dict(settings["smooth"])
        y = smooth(y, **params)
        operations.append({"operation": "smooth", "params": params})
    return y, base, operations, check_bands(raw, y, x, windows, settings["depth_warn"])


def transmittance(absorbance):
    with np.errstate(over="raise", invalid="raise"):
        return 100 * 10**(-absorbance)


def max_transmittance(axis, values):
    """The highest %T of a spectrum, whatever its axis (the lowest absorbance is the highest %T)."""
    if axis == TRANS:
        return float(values.max())
    return float(transmittance(values.min()))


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


def correct_spectrum(x, original, axis, settings):
    """Correct a trace in its own units (`axis`: ABS or TRANS): (y, baseline in absorbance or
    None, record). The record has the operations, the diagnostics and the warnings."""
    if axis == TRANS and np.any(original <= 0):
        raise ValueError("transmittance must be positive for conversion to absorbance")
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        raw = -np.log10(original / 100) if axis == TRANS else original
        corrected, base, operations, diagnostics = correct(x, raw, settings)
        y = corrected
        if axis == TRANS:
            # Keep every untouched sample exact through the log round trip.
            changed = corrected != raw
            y = original.copy()
            y[changed] = transmittance(corrected[changed])
    record = {"operations": operations, **diagnostics,
              "raw_max": max_transmittance(axis, original),
              "corrected_max": max_transmittance(axis, y)}
    overshoot = _overshoot(record["raw_max"], record["corrected_max"])
    if overshoot:
        record["warnings"].append(overshoot)
    return y, base, record


def drawn(x, y, clip):
    """The trace as the plain CSV holds it: from `clip` cm^-1 up, x to 3 and y to 4 decimals."""
    keep = x >= clip
    return (np.array([float(f"{v:.3f}") for v in x[keep]]),
            np.array([float(f"{v:.4f}") for v in y[keep]]))


def correct_drawn(x, y, settings, clip):
    """What `irspec session`, `preview` and `edit` share: the %T trace of the plain CSV and its
    correction, (x, raw, corrected, record), corrected to the decimals its CSV gets.
    ValueError when the correction cannot be made."""
    x, raw = drawn(*spectrum(x, y), clip)
    x, raw = spectrum(x, raw)
    try:
        y, _, record = correct_spectrum(x, raw, TRANS, settings)
    except FloatingPointError as err:
        raise ValueError(f"the correction leaves the number range ({err})") from err
    return x, raw, drawn(x, y, clip)[1], record


def caption_note(operations):
    """The sentence a corrected figure's caption gets."""
    notes = []
    for op in operations:
        params = op["params"]
        if op["operation"] == "despike":
            notes.append(f"{op['count']} spike samples replaced")
        elif op["operation"] == "smooth":
            notes.append(f"Savitzky-Golay smoothing ({params['window']} points, "
                         f"order {params['order']})")
        elif op["method"] == "offset":
            windows = ", ".join(f"{a:g}-{b:g}" for a, b in params["flat_windows"])
            notes.append(f"constant baseline subtracted (median over {windows})")
        elif op["method"] == "anchors":
            notes.append("baseline subtracted through anchors at "
                         + ", ".join(f"{a:g}" for a in params["anchors"]))
        else:
            notes.append(f"asymmetric least squares baseline subtracted "
                         f"(lam = {params['lam']:g}, p = {params['p']:g})")
    return "Corrected trace: " + "; ".join(notes)
