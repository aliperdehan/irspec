// The page of `irspec gui`: asks for the folder's list and its spectra, fills the three columns and
// sends each change as the words of one `irspec edit` command.
// Titles and names come from files, so they are only ever set as text, never as HTML.
import {CLICK, FAST, Plot, ZOOM_PER_CLICK, isIR, make, movable, number, peakText, round, roundStep, thumbnail} from "/gui/plot.js";
import {Comparison} from "/gui/compare.js";
import {figures} from "/gui/figure.js";

const GROUPS = {ir: "IR", uvvis: "UV-Vis", gc: "GC", calibration: "Calibration"};
const THUMB = [54, 36];
const CHIPS = 15;                 // peaks listed before "16 more"
const MOVE_PAUSE = 700;           // ms without a key or scrolling until a moved peak or number is saved, as one change
const STEPS = 1000;               // a number of the range slides in about this many steps over the whole range
const PICKER_STEP = {threshold: 0.1, prominence: 0.1, distance: 0.5}, GC_STEP = {min_prominence: 1, window: 0.01};
const STIFFNESS = [2, 9];          // the slider's ends, as powers of ten
const SMOOTHING = 31;             // its widest window in points, unless a wider one is stored
const COMPARED = 6;               // spectra in one comparison: as many as there are colours (compare.py)
const PER_STEP = {drag: 2, scroll: 12};         // pixels for one step of a number

const ENDS = [["x0", "x", 0], ["x1", "x", 1], ["y0", "y", 0], ["y1", "y", 1]];   // the fields of the range

const $ = id => document.getElementById(id);
const state = {folder: null, spectra: new Map(), file: null, round: 0, stale: true, allChips: false,
               last: null,        // {file, command} of the newest change
               move: null,        // {file, from, to, timer} of a peak on its way
               slide: null,       // {input, value, step, timer, save} of a number on its way
               compared: {files: [], stacked: false, labelled: {together: false, stacked: true}, r: [], round: 0}};      // the Compare tab
const plot = new Plot($("plot"), {
  view: showWaysBack,
  place: placeBubble, pointer: showReading,
  choose: i => choosePeak(i === plot.chosen ? null : i),
  add: addPeak,
  nudge: peakNudged,
  range: (key, value) => change([state.file, "set", `${key}=${value}`]),
  points: placePoints,
});
const comparison = new Comparison($("comparison"), {
  view: whole => { $("whole").hidden = whole; if (!comparison.hovered) showCompare(null); },
  place() {}, pointer: showCompare, choose() {}, add() {},
});

const figure = figures({
  ask, post, settled, say: notice, file: () => state.file, folder: () => state.folder, mayDraw: () => Boolean(plot.spectrum),
  sortFirst: () => askToSort(state.folder.setup), reload: async () => { await load(); showChosen(true); },
  command: text => { $("command").textContent = text; },
  // For the window's own picture: the spectra it can draw, and the plot as it stands.
  spectra: async () => {
    await rest;
    return state.folder.spectra.map(s => state.spectra.get(s.file)).filter(s => s && !s.failed);
  },
  plot: () => ({view: shown().isWhole() ? null : shown().view, size: shown().full,
                ...comparing() ? {compared: {list: comparison.list, stacked: comparison.stacked, labelled: comparison.labelled}}
                               : {spectrum: plot.spectrum, original: plot.original}}),
  comparison: () => comparing() ? wished() : null,
});

// ---- the tabs -----------------------------------------------------------------------------------------
// The panel serves both: in the Figure tab a change draws the figure again.
const tab = () => document.querySelector("#tabs input:checked").value;
const comparing = () => tab() === "compare", shown = () => comparing() ? comparison : plot;

async function showTab(name) {
  if (!state.folder) name = "edit";
  document.querySelector(`#tabs [value=${name}]`).checked = true;
  const drawn = name === "figure";
  if (name !== "edit") { if (plot.placing) setPlacing(false); choosePeak(null); await settled(); }
  if (tab() !== name) return;                    // turned back meanwhile
  $("plot").toggleAttribute("hidden", name !== "edit");
  $("comparison").toggleAttribute("hidden", !comparing());
  $("reading").hidden = $("zoom").hidden = drawn;
  if (!drawn) $("figure").hidden = true;
  figure.turn(drawn);
  $("compared").hidden = !comparing();
  if (!state.folder) return;
  if (comparing()) beginComparing();
  markList();
  showChosen(true);
}
for (const input of document.querySelectorAll("#tabs input")) input.addEventListener("change", () => showTab(input.value));

// ---- asking the server ------------------------------------------------------------------------------
let queue = Promise.resolve();
// One question at a time, so an answer from before a change can never land after it.
const turn = ask => queue = queue.catch(() => {}).then(ask);

async function ask(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    const gone = new Error("irspec has stopped. Start it again in the terminal, then open the address it prints.");
    gone.stopped = true;
    throw gone;
  }
  const answer = await response.json();
  if (!response.ok) throw new Error(answer.error);
  return answer;
}

function post(path, body) { return ask(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}); }

function say(text) {
  $("message").textContent = text || "";
  $("message").hidden = !text;
}

function notice(text) {
  $("notice-text").textContent = text || "";
  $("notice").hidden = !text;
}

// ---- changes ----------------------------------------------------------------------------------------
// What is still on its way is saved before anything else happens.
async function settled() {
  await slideSettled();
  await peakSettled();
}

// `words` are what follows `irspec edit DIR`. `pick`: choose the peak that this adds or moves, or the
// one nearest to this place when there was one already.
async function change(words, pick = null) {
  await settled();
  await save(() => sendEdit(words), pick);
}

async function sendEdit(words) {
  const {folder} = state, body = {words, revision: folder.revision};
  if (!folder.spectra.find(s => s.file === words[0])?.listed && folder.setup.moves.length) {
    if (!await askToSort(folder.setup)) return null;
    body.file_first = true;
  }
  return post("/api/edit", body);
}

// While a slider moves the plot shows what letting go would save. Only the newest wish is asked for.
let wish = null, asking = false;
async function tryOut(words) {
  wish = {file: state.file, words};
  if (asking) return;
  asking = true;
  await turn(async () => {
    while (wish) {
      const {file, words: now} = wish;
      wish = null;
      try {
        const {spectrum} = await post("/api/try", {words: [file, ...now], revision: state.folder.revision});
        if (file === state.file) { plot.show(spectrum, true, true); drawWarnings(spectrum); }
      } catch { /* saving it says what is wrong */ }
    }
  });
  asking = false;
}

function keep(words) {
  wish = null;
  return change([state.file, ...words]);
}

async function history(which) {
  await settled();
  if (state.folder?.[which]) await save(() => post(`/api/${which}`, {revision: state.folder.revision}), null);
}

async function save(send, pick) {
  let failed = null;
  await turn(async () => {
    try {
      const answer = await send();
      if (answer) take(answer, pick);
      else showChosen(true);                       // "Not now": back to what is saved
      notice(answer?.notice);
    } catch (error) {
      failed = error;
    }
  });
  if (!failed) return;
  if (failed.stopped) { say(failed.message); return; }
  await load().catch(() => { state.stale = true; });       // the folder may have changed: show it as it is
  showChosen(true);
  notice(failed.message);
}

function take({folder, spectrum, error, command, changes, file}, pick) {
  setFolder(folder);
  if (file && file !== state.file && folder.spectra.some(s => s.file === file)) state.file = file;
  if (spectrum) state.spectra.set(spectrum.file, spectrum);
  else if (file) state.spectra.set(file, {failed: error});
  state.last = command ? {file: state.file, command} : null;
  drawList();
  for (const s of folder.spectra) drawThumb(s.file);
  showChosen(true);
  if (pick === null || !spectrum) return;
  const added = changes.filter(c => c.key === "peak" && c.new).map(c => c.new[0]).sort((a, b) => Math.abs(a - pick) - Math.abs(b - pick));
  const i = nearestPeak(spectrum, added[0] ?? pick);
  if (i !== null) choosePeak(i);
}

function nearestPeak({peaks}, x) {
  if (!peaks.length) return null;
  return peaks.reduce((best, p, i) => Math.abs(p[0] - x) < Math.abs(peaks[best][0] - x) ? i : best, 0);
}

function askToSort({moves, command, back}) {
  $("ask-moves").replaceChildren(...moves.map(([into, names]) => {
    const li = document.createElement("li"), folder = document.createElement("b");
    folder.textContent = `${into}/`;
    li.append(folder, ` ${names.join(", ")}`);
    return li;
  }));
  $("ask-back").textContent = back;
  $("ask-command").textContent = command;
  $("ask").returnValue = "no";
  $("ask").showModal();
  return new Promise(done => $("ask").addEventListener("close", () => done($("ask").returnValue === "yes"), {once: true}));
}

// ---- the list ------------------------------------------------------------------------------------
function setFolder(folder) {
  const order = Object.keys(GROUPS);             // as listed: by kind, then in the manifest's order
  folder.spectra.sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
  state.folder = folder;
  document.querySelector("#tabs [value=figure]").parentNode.hidden = !folder.drawers.some(d => d.shows);      // no TeX, matplotlib or R
  for (const which of ["undo", "redo"]) {
    const button = $(which), name = which === "undo" ? "Undo" : "Redo";
    button.disabled = !folder[which];
    button.title = folder[which] ? `${name}: ${folder[which]}` : name;
  }
}

function drawList() {
  const {folder} = state, list = $("list"), groups = new Map();
  const count = folder.spectra.filter(s => s.kind !== "calibration").length;
  document.title = `${folder.name} – irspec`;
  $("folder").textContent = $("drop-folder").textContent = folder.name;
  $("count").textContent = count === 1 ? "1 spectrum" : `${count} spectra`;
  $("files").accept = folder.takes.join(",");
  for (const item of folder.spectra) groups.set(item.kind, [...(groups.get(item.kind) || []), item]);
  const focused = document.activeElement?.dataset?.file;
  list.replaceChildren();
  for (const [kind, title] of Object.entries(GROUPS)) {
    if (!groups.has(kind)) continue;
    const heading = document.createElement("h2");
    heading.textContent = title;
    list.append(heading, ...groups.get(kind).map(listItem));
  }
  markList();
  if (focused) button(focused)?.focus();
}

// What is chosen in Edit, or the spectra that are compared, each in its colour.
function markList() {
  const {spectra} = state.folder, {files} = state.compared, kind = spectra.find(s => s.file === files[0])?.kind;
  for (const node of $("list").querySelectorAll("button")) {
    const {file} = node.dataset, item = spectra.find(s => s.file === file), i = files.indexOf(file);
    node.className = item.note ? "item bare" : "item";
    node.title = file;
    node.removeAttribute("aria-pressed");
    node.removeAttribute("aria-current");
    if (comparing()) {
      node.setAttribute("aria-pressed", String(i >= 0));
      if (i >= 0) node.classList.add(`c${i + 1}`);
      if (kind && item.kind !== kind) { node.classList.add("other"); node.title = `${file}: another kind, so it begins a new comparison`; }
    } else if (file === state.file) node.setAttribute("aria-current", "true");
  }
}

function listItem(item) {
  const node = document.createElement("button"), text = document.createElement("span");
  node.type = "button";
  node.dataset.file = item.file;
  text.textContent = item.title;
  node.append(make("svg", {viewBox: `0 0 ${THUMB.join(" ")}`, "aria-hidden": "true"},
                   make("path", {class: "area"}), make("path", {class: "line"})), text);
  node.addEventListener("click", () => comparing() ? compareToo(item.file) : choose(item.file));
  return node;
}

const button = file => [...$("list").querySelectorAll("button")].find(b => b.dataset.file === file);

function drawThumb(file) {
  const spectrum = state.spectra.get(file), node = button(file);
  if (!spectrum || spectrum.failed || !node) return;
  const line = thumbnail(spectrum, ...THUMB);
  node.querySelector(".line").setAttribute("d", line);
  node.querySelector(".area").setAttribute("d", line && `${line}V${THUMB[1]}H${line.match(/^M(-?[\d.]+)/)[1]}Z`);
}

// ---- one spectrum --------------------------------------------------------------------------------
async function choose(file) {
  if (file === state.file) return;
  await settled();
  state.file = file;
  state.allChips = false;
  if (plot.placing) setPlacing(false);
  notice();
  markList();
  showChosen();
}

function showChosen(keep = false) {
  if (comparing()) { showCompared(true); return; }
  const item = state.folder.spectra.find(s => s.file === state.file), spectrum = state.spectra.get(state.file);
  if (!item) {
    plot.show(null);
    $("panel").hidden = $("export").hidden = true;
    $("command").textContent = state.folder.command;
    figure.show();
    say(`No spectra here yet. Drop ${state.folder.takes.join(", ")} files on this page.`);
    return;
  }
  const trouble = item.note || spectrum?.failed;
  if (!spectrum && !trouble) return;            // on its way; what is on the screen stays until then
  say(trouble);
  const chosen = keep && plot.chosen !== null ? plot.spectrum.peaks[plot.chosen][0] : null;
  plot.show(trouble ? null : spectrum, keep);
  if (!trouble && chosen !== null) {              // the same peak, although its place in the list may be another
    const i = spectrum.peaks.findIndex(p => p[0] === chosen);
    plot.choose(i < 0 ? null : i);
  }
  $("panel").hidden = Boolean(trouble);
  $("export").hidden = false;
  const last = state.last?.file === state.file ? state.last.command : null;
  $("command").textContent = last || (!trouble && spectrum.command) || state.folder.command;
  if (!trouble) drawPanel(spectrum);
  figure.show();
}

const plain = (value, span) => number(value, Math.max(0, 2 - Math.floor(Math.log10(span)))).replace(/\u2009/g, "").replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");

// A field shows what is saved, except while someone is typing in it or sliding it.
function fill(input, text) {
  const typing = state.slide?.input === input || input === document.activeElement && input.value !== input.dataset.saved;
  input.dataset.saved = text;
  if (!typing) input.value = text;
}

function drawPanel(spectrum) {
  const ir = isIR(spectrum), {picker} = spectrum;
  fill($("title"), spectrum.title);
  for (const [id, axis, end] of ENDS) {          // a limit that was set as it was set, the others rounded
    const own = spectrum.own_range[plot.keyOf({axis, end})], pair = axis === "x" ? spectrum.xlim : spectrum.limits;
    fill($(id), own === undefined ? plain(pair[end], Math.abs(pair[1] - pair[0])) : String(own).replace("-", "−"));
  }
  $("pair").classList.toggle("wide", ENDS.some(([id]) => $(id).value.length > 4));
  showWaysBack(plot.isWhole());
  drawCleanup(spectrum);
  const gc = spectrum.requests;
  $("panel").dataset.kind = spectrum.kind;
  $("settings-toggle").hidden = !ir && !gc;
  $("again").hidden = gc ? gc.automatic : !ir && spectrum.peaks_from !== "manifest.json";
  $("again").textContent = ir ? "Pick again" : gc ? "Automatic" : "As in the file";
  $("again").title = ir ? "Pick automatically; replaces changes made by hand" : gc ? "Label every peak that is high enough; the names are lost" : "The peaks that the instrument's file has";
  $("peak-count").hidden = ir;
  $("peak-count").textContent = spectrum.peaks.length;
  $("picker").hidden = !ir || !picker.found.length;
  $("settings").hidden = !ir && !gc || $("settings-toggle").getAttribute("aria-expanded") !== "true";
  if (ir) {
    const many = $("many");
    many.max = picker.found.length;
    many.value = spectrum.peaks.length;
    showMany(spectrum.peaks.length);
    for (const key of ["threshold", "prominence", "distance"]) fill($(key), String(Number(picker[key].toPrecision(6))));
    $("defaults").hidden = !["threshold", "prominence", "distance"].some(k => picker.own.includes(k));
  }
  if (gc) {
    for (const key of Object.keys(GC_STEP)) fill($(key), String(gc[key]));
    $("defaults").hidden = !gc.own.length;
  }
  $("peak-source").textContent = !spectrum.peaks.length ? "No peaks are labelled. Click a band in the plot to add one."
    : ir ? (picker.automatic ? "" : "These are not the automatic picks.")
    : gc ? (gc.automatic ? "Picked automatically. Click one to name it." : "") : spectrum.peaks_from === "manifest.json" ? "" : "As stored in the file.";
  drawChips(spectrum);
}

// Reset stands for whatever is not as it was at first: the zoom, the figure's range, or both.
function showWaysBack(whole) {
  $("whole").hidden = whole;
  $("range-zoom").hidden = whole;
  $("range-reset").hidden = whole && !Object.keys(plot.spectrum?.own_range || {}).length;
  if (!plot.hovered) showReading(null);
}

function drawCleanup(spectrum) {
  $("cleanup").hidden = !spectrum.cleanup;
  if (!spectrum.cleanup) return;
  const {baseline, smooth, despike} = spectrum.cleanup.steps, method = baseline?.method || "";
  for (const input of $("baseline").querySelectorAll("input")) input.checked = input.value === method;
  $("flat").hidden = method !== "offset";
  $("points").hidden = method !== "anchors";
  $("stiff").hidden = method !== "asls";
  if (method === "offset") fill($("windows"), baseline.flat_windows.map(w => w.join("–")).join(", "));
  if (method === "anchors") $("points-count").textContent = `${baseline.anchors.length} points`;
  else if (plot.placing) setPlacing(false);
  if (method === "asls") {
    const [least, most] = STIFFNESS, at = Math.round(2 * Math.log10(baseline.lam));
    $("stiffness").min = Math.min(2 * least, at);
    $("stiffness").max = Math.max(2 * most, at);
    $("stiffness").value = at;
    showStiffness(baseline.lam);
  }
  const at = smooth ? (smooth.window - 3) / 2 : 0;
  $("smoothing").max = Math.max((SMOOTHING - 3) / 2, at);
  $("smoothing").value = at;
  showSmoothing(smooth?.window);
  $("spikes").checked = Boolean(despike);
  $("cleanup-off").hidden = $("original-row").hidden = !(baseline || smooth || despike);
  drawWarnings(spectrum);
}

function drawWarnings(spectrum) {
  $("warnings").replaceChildren(...spectrum.cleanup.said.map(text => {
    const li = document.createElement("li");
    li.textContent = text;
    return li;
  }));
}

const part = input => input.style.setProperty("--part", `${(input.value - input.min) / (input.max - input.min) * 100}%`);

// 1000000 as 10⁶, 300000 as 3×10⁵.
function showStiffness(lam) {
  const power = Math.floor(Math.log10(lam) + 1e-9), first = Number((lam / 10 ** power).toFixed(2));
  $("stiffness-value").textContent = `${first === 1 ? "" : `${first}×`}10${String(power).replace(/./g, c => c === "-" ? "⁻" : "⁰¹²³⁴⁵⁶⁷⁸⁹"[c])}`;
  part($("stiffness"));
}

function showSmoothing(points) {
  $("smoothing-value").textContent = points ? `${points} points` : "Off";
  part($("smoothing"));
}

function setPlacing(on) {
  if (on) { choosePeak(null); if (tab() === "figure") showTab("edit"); }
  plot.placing = on;
  $("place").textContent = on ? "Done" : "Place them";
  $("place").setAttribute("aria-pressed", String(on));
  if (plot.spectrum) plot.draw();
  showReading(null);
}

// The points of the baseline as the plot has them now; `moving`: one is still being dragged.
function placePoints(list, moving) {
  const points = [...new Set(list)].sort((a, b) => a - b), words = ["set", `process.baseline.anchors=${points.join(",")}`];
  if (points.length < 2) {
    if (moving) return;
    showChosen(true);
    notice("A baseline needs at least two points.");
  } else if (moving) tryOut(words);
  else keep(words);
}

function drawChips(spectrum) {
  const chips = spectrum.peaks.map((peak, i) => {
    const chip = document.createElement("button"), {value, name} = peakText(spectrum, i);
    chip.type = "button";
    chip.textContent = value;
    if (name) chip.append(document.createElement("br"), name);
    chip.dataset.i = i;
    chip.setAttribute("aria-pressed", String(plot.chosen === i));
    chip.addEventListener("click", () => choosePeak(plot.chosen === i ? null : i));
    return chip;
  });
  if (spectrum.xlim[0] > spectrum.xlim[1]) chips.reverse();
  const hidden = chips.length - CHIPS, more = $("more");
  $("peaks").replaceChildren(...(hidden > 0 && !state.allChips ? chips.slice(0, CHIPS) : chips));
  more.hidden = hidden <= 0;
  more.textContent = state.allChips ? "Show fewer" : `${hidden} more`;
}

// ---- several spectra ---------------------------------------------------------------------------------
// The comparison is only looked at and exported: nothing of it is saved in manifest.json.
const wished = () => ({files: comparison.list.map(s => s.file), layout: comparison.stacked ? "stacked" : "together", labels: comparison.labelled});

// It begins with the spectrum one was looking at, and stays as it was when one comes back to it.
function beginComparing() {
  const {spectra} = state.folder, {compared} = state, item = spectra.find(s => s.file === state.file);
  const kind = spectra.find(s => s.file === compared.files[0])?.kind;
  if (item && !item.note && item.kind !== kind) compared.files = [item.file];
}

function compareToo(file) {
  const {spectra} = state.folder, {compared} = state, item = spectra.find(s => s.file === file);
  notice();
  if (item.note) { notice(item.note); return; }
  if (compared.files.includes(file)) compared.files = compared.files.filter(f => f !== file);
  else if (spectra.find(s => s.file === compared.files[0])?.kind !== item.kind) compared.files = [file];
  else if (compared.files.length >= COMPARED) { notice(`At most ${COMPARED} spectra can be compared: more colours cannot be told apart.`); return; }
  else compared.files.push(file);
  markList();
  showCompared(true);
}

async function showCompared(keep = false) {
  const {compared, folder} = state, round = ++compared.round;
  compared.files = compared.files.filter(file => folder.spectra.some(s => s.file === file && !s.note));
  const list = compared.files.map(file => state.spectra.get(file)).filter(s => s && !s.failed), several = list.length > 1;
  const axes = [...new Set(list.map(s => s.axis))];
  $("panel").hidden = true;
  $("export").hidden = !several;
  say(compared.files.length ? null : folder.spectra.length ? "Click the spectra on the left that you want to compare." : `No spectra here yet. Drop ${folder.takes.join(", ")} files on this page.`);
  const stacked = compared.stacked || axes.length > 1, arranged = stacked ? "stacked" : "together";
  comparison.compare(list, {stacked, labelled: compared.labelled[arranged]}, keep);
  $("labelled").checked = compared.labelled[arranged];
  compared.r = [];
  drawCompared(list);
  $("compared-note").textContent = several ? "" : "Click more spectra on the left to add them.";
  $("arrange-note").textContent = axes.length > 1 ? `${axes.join(" and ")} cannot share an axis.` : "";
  for (const input of $("arrange").querySelectorAll("input")) {
    input.checked = (input.value === "stacked") === Boolean(comparison.stacked);
    input.disabled = input.value === "together" && axes.length > 1;
  }
  $("command").textContent = folder.command;
  if (!several) return;
  try {
    const {r, command} = await post("/api/compare", wished());
    if (round !== compared.round || !comparing()) return;
    compared.r = r;
    $("command").textContent = command;
    drawCompared(list);
  } catch (error) {
    if (round === compared.round && comparing()) notice(error.message);
  }
}

function drawCompared(list) {
  const {r} = state.compared;
  $("compared-list").replaceChildren(...list.map(({title, file}, i) => {
    const li = document.createElement("li"), mark = document.createElement("i"), name = document.createElement("span");
    const value = document.createElement("output"), remove = document.createElement("button");
    li.className = `c${i + 1}`;
    name.textContent = title;
    Object.assign(remove, {type: "button", textContent: "×", title: "Take it out of the comparison"});
    remove.setAttribute("aria-label", `Take ${title} out`);
    remove.addEventListener("click", () => compareToo(file));
    li.append(mark, name, value, remove);
    if (typeof r[i] === "number") {
      const like = document.createElement("small");
      like.textContent = `r = ${r[i].toFixed(3)} with the first`;
      like.title = "How alike the two curves are, 1 for the same: what irspec corr says";
      li.append(like);
    }
    return li;
  }));
}

// The place of the pointer above the plot, the value of each spectrum there beside its name.
function showCompare(at) {
  const {spectrum} = comparison, rows = $("compared-list").querySelectorAll("output");
  rows.forEach((row, i) => { const v = at?.values[i] ?? null; row.textContent = v === null ? "" : number(v, Math.abs(v) >= 10 ? 1 : 3); });
  if (!comparing()) return;
  $("reading").textContent = !spectrum ? "" : at ? number(at.x, spectrum.kind === "gc" ? 2 : 1) + (unit[spectrum.kind][0] || " cm⁻¹")
    : comparison.stacked ? "" : comparison.isWhole() ? "Drag a box to zoom in, scroll to move." : BACK;
}

for (const input of $("arrange").querySelectorAll("input")) input.addEventListener("change", () => { state.compared.stacked = input.value === "stacked"; showCompared(true); });
$("labelled").addEventListener("change", () => { state.compared.labelled[wished().layout] = $("labelled").checked; showCompared(true); });

// ---- the chosen peak ---------------------------------------------------------------------------------
async function choosePeak(i) {
  if (i !== null && tab() === "figure") await showTab("edit");          // only the plot can show it
  if (state.move) {                              // saving a move redraws the peaks: find this one again
    const x = i === null ? null : plot.spectrum.peaks[i][0], same = i === plot.chosen;
    await settled();
    if (same) return;
    i = x === null ? null : nearestPeak(plot.spectrum, x);
  }
  plot.choose(i);
  if (i !== null && plot.spectrum && !$("peaks").querySelector(`[data-i="${i}"]`)) state.allChips = true;
  if (plot.spectrum) drawChips(plot.spectrum);
  if (i !== null) $("plot").focus({preventScroll: true});       // so the arrow keys move it
}

const unit = {ir: ["", " %T"], uvvis: [" nm", ""], gc: [" min", ""]};

function placeBubble(box) {
  const bubble = $("bubble"), {spectrum} = plot;
  bubble.hidden = !box;
  if (!box) return;
  const [ofX, ofY] = unit[spectrum.kind];
  $("bubble-x").textContent = plot.chosenText(box.at, plot.chosen).value + ofX;
  $("bubble-y").textContent = number(box.value, Math.abs(box.value) >= 10 ? 0 : 2) + ofY;
  $("bubble-move").hidden = !movable(spectrum);
  $("bubble-name").hidden = !spectrum.requests;
  if (spectrum.requests) fill($("bubble-name"), peakText(spectrum, plot.chosen).name);
  const stage = $("stage").getBoundingClientRect(), {width, height} = bubble.getBoundingClientRect();
  const left = box.x - 24 - width;
  bubble.style.left = `${left > 8 ? left : Math.min(box.x + 24, stage.width - width - 8)}px`;
  bubble.style.top = `${Math.max(8, Math.min(stage.height - height - 8, box.y - height / 2))}px`;
}

function peakNudged(to) {
  const from = state.move?.from ?? plot.spectrum.peaks[plot.chosen][0];
  clearTimeout(state.move?.timer);
  state.move = {file: state.file, from, to, timer: setTimeout(peakSettled, MOVE_PAUSE)};
}

// Save a peak that was moved with the arrows, now.
async function peakSettled() {
  const {move} = state;
  if (!move) return;
  clearTimeout(move.timer);
  state.move = null;
  if (move.to === move.from) return;
  await save(() => sendEdit([move.file, "peak", "move", String(move.from), "--to", String(move.to)]), move.to);
}

async function removePeak() {
  await settled();
  if (plot.chosen === null) return;
  const {spectrum} = plot, i = plot.chosen, words = spectrum.requests ? withoutPeak(spectrum, i) : ["peak", "remove", String(spectrum.peaks[i][0])];
  if (!words) { notice("One label has to stay: a chromatogram without any requested peak is labelled automatically."); return; }
  choosePeak(null);
  await change([state.file, ...words]);
}

function addPeak(x) {
  const {spectrum} = plot;
  if (isIR(spectrum)) { change([state.file, "peak", "add", x.toFixed(1)], x); return; }
  const there = spectrum.peaks.findIndex(p => time(p[0]) === time(x));
  if (there >= 0) choosePeak(there);
  else change([state.file, "peak", "add", ...spectrum.requests ? shownToo(spectrum, x) : [time(x)]], x);
}

// ---- the names of GC peaks -----------------------------------------------------------------------------
// GC labels are either picked automatically or asked for, never both. So the first change by hand asks for
// all the ones that are shown, and nothing disappears.
const time = x => String(Number(x.toFixed(2)));

function shownToo({peaks, requests}, ...more) {
  return [...requests.automatic ? peaks.map(p => time(p[0])).filter(t => !more.some(m => String(m).split("=")[0] === t)) : [],
          ...more.map(m => typeof m === "number" ? time(m) : m)].sort((a, b) => parseFloat(a) - parseFloat(b));
}

// The request that a label comes from: {key, all, own}, `own` one of the pairs [time, name] in `all`.
function requested({peaks, requests}, i) {
  const pairs = ["compounds", "solvent"].flatMap(key => requests[key].map(own => ({key, all: requests[key], own})));
  return pairs.reduce((best, p) => !best || Math.abs(p.own[0] - peaks[i][0]) < Math.abs(best.own[0] - peaks[i][0]) ? p : best, null);
}

const solvents = pairs => pairs.length ? ["set", `solvent=${pairs.map(([t, name]) => name ? `${t}=${name}` : t).join(",")}`] : ["unset", "solvent"];

function withoutPeak(spectrum, i) {
  if (spectrum.peaks.length < 2) return null;
  if (spectrum.requests.automatic) return ["peak", "add", ...spectrum.peaks.filter((p, n) => n !== i).map(p => time(p[0]))];
  const {key, all, own} = requested(spectrum, i);
  return key === "solvent" ? solvents(all.filter(p => p !== own)) : ["peak", "remove", String(own[0])];
}

function namedPeak(spectrum, i, name) {
  if (spectrum.requests.automatic) return ["peak", "add", ...shownToo(spectrum, `${time(spectrum.peaks[i][0])}=${name}`)];
  const {key, all, own} = requested(spectrum, i);
  return key === "solvent" ? solvents(all.map(p => p === own ? [own[0], name] : p)) : ["peak", "add", `${own[0]}=${name}`];
}

const BACK = "Right-click, or click with two fingers, to zoom back out.";

function showReading(at) {
  if (comparing()) return;
  const {spectrum} = plot, line = $("reading");
  if (!spectrum || !at) {
    line.textContent = !spectrum ? "" : plot.placing ? "Click to add a point. Drag one to move it, click it to remove it." : !plot.isWhole() ? BACK : `Click a band to label it. Drag a box to zoom in, scroll to move.`;
    return;
  }
  const [ofX, ofY] = unit[spectrum.kind], digits = spectrum.kind === "gc" ? 2 : 1;
  line.textContent = `${number(at[0], digits)}${ofX || " cm⁻¹"} · ${number(at[1], Math.abs(at[1]) >= 10 ? 1 : 3)}${ofY}`;
}

// ---- the panel ------------------------------------------------------------------------------------------
// A field is saved when it is left or Enter is pressed; Escape puts the saved text back.
// `slides` ({step(), put(value, step)}) is for a number that can also be dragged up or down.
function field(id, words, slides) {
  const input = $(id);
  const save = () => {
    const text = input.value.trim();
    if (text === input.dataset.saved) { input.value = text; plot.letEnd(); return; }
    const asked = words(text);
    input.dataset.saved = input.value;             // from here on the answer may replace it
    if (asked) return change([state.file, ...asked]);
    showChosen(true);
    notice(`${text} is not a number.`);
  };
  const finish = () => state.slide?.input === input ? slideSettled() : save();
  input.addEventListener("change", finish);
  input.addEventListener("blur", finish);          // a number that was slid sends no change event
  input.addEventListener("keydown", event => {
    if (event.key === "Enter") {
      event.preventDefault();                      // or it also answers the question that this may open
      finish();
      input.select();
    }
    if (event.key !== "Escape") return;
    dropSlide();
    input.value = input.dataset.saved;
    input.blur();
  });
  if (slides) sliding(input, slides, save);
}

function dropSlide() {
  clearTimeout(state.slide?.timer);
  state.slide = null;
}

async function slideSettled() {
  const {slide} = state;
  if (!slide) return;
  dropSlide();
  await slide.save();
}

// Drag a number up or down; or click it, then scroll over it or press ↑ ↓. It is saved when it stops.
function sliding(input, {step, put}, save) {
  let press = null;
  const by = (steps, pause) => {
    const now = parsed(input.value);
    if (!state.slide && now === null) return;
    const slide = state.slide ||= {input, value: Number(now), step: step(), timer: null, save};
    slide.value += steps * slide.step;
    const shown = put(slide.value, slide.step);
    if (Math.abs(shown - slide.value) > slide.step) slide.value = shown;      // at the end it stops
    input.value = String(shown).replace("-", "−");
    clearTimeout(slide.timer);
    if (pause) slide.timer = setTimeout(slideSettled, MOVE_PAUSE);
  };
  input.classList.add("slides");
  input.title = "Drag up or down, or click and scroll";
  input.addEventListener("input", dropSlide);      // typing goes on from what stands there
  input.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    press = {x: event.clientX, y: event.clientY, typing: input === document.activeElement, moved: false};
    input.setPointerCapture(event.pointerId);
  });
  input.addEventListener("mousedown", event => { if (input !== document.activeElement) event.preventDefault(); });
  input.addEventListener("pointermove", event => {
    if (!press) return;
    const up = press.y - event.clientY;
    if (!press.moved) {
      if (Math.abs(up) < CLICK || Math.abs(up) < Math.abs(event.clientX - press.x)) return;
      press.moved = true;
      input.blur();
      document.body.classList.add("sliding");
    }
    by(up / PER_STEP.drag);
    press.y = event.clientY;
  });
  const release = event => {
    if (!press) return;
    const {moved, typing} = press;
    press = null;
    document.body.classList.remove("sliding");
    if (moved) slideSettled();
    else if (!typing && event.type === "pointerup") { input.focus(); input.select(); }
  };
  input.addEventListener("pointerup", release);
  input.addEventListener("pointercancel", release);
  input.addEventListener("wheel", event => {
    if (input !== document.activeElement || event.ctrlKey || !event.deltaY) return;      // else the panel scrolls
    event.preventDefault();
    const pixels = event.deltaY * (event.deltaMode === 0 ? 1 : 16);
    // Fingers up make it larger. Safari tells when the Mac turns scrolling round; elsewhere it is as in a number field.
    by((event.webkitDirectionInvertedFromDevice ? pixels : -pixels) / PER_STEP.scroll, true);
  }, {passive: false});
  input.addEventListener("keydown", event => {
    const steps = {ArrowUp: 1, ArrowDown: -1}[event.key];
    if (!steps || event.metaKey || event.ctrlKey || event.altKey) return;
    event.preventDefault();
    by(steps * (event.shiftKey ? FAST : 1), true);
  });
}

function parsed(text) {
  const value = text.replace(/[\s\u2009]/g, "").replace("−", "-").replace(",", ".");
  return value !== "" && Number.isFinite(Number(value)) ? String(Number(value)) : null;
}

const numeric = (words, empty) => text => text === "" ? empty() : parsed(text) === null ? null : words(parsed(text));

field("title", text => text ? ["set", `title=${text}`] : ["unset", "title"]);
for (const [id, axis, end] of ENDS) {
  const key = () => plot.keyOf({axis, end});
  field(id, numeric(value => ["set", `${key()}=${value}`], () => ["unset", key()]), {
    step: () => { const [a, b] = plot.range()[axis]; return roundStep(Math.abs(b - a) / STEPS); },
    put: (value, step) => plot.tryEnd(axis, end, value, step),
  });
}
for (const key of ["threshold", "prominence", "distance"]) {
  field(key, numeric(value => ["peak", "auto", `--${key}`, value], () => ["peak", "auto", `--${key}`, "default"]), {
    step: () => PICKER_STEP[key], put: (value, step) => Math.max(0, round(value, step)),
  });
}
$("range-reset").addEventListener("click", () => {
  const own = Object.keys(plot.spectrum.own_range);
  plot.reset();
  showWaysBack(true);                            // the plot is not drawn while the Figure tab is open
  if (own.length) change([state.file, "unset", ...own]);
});
// The figure then shows what the plot showed, so the zoom has done its work and the plot is whole again.
$("range-zoom").addEventListener("click", async () => {
  await settled();
  const {file} = state, range = Object.entries(plot.viewAsRange(1 / STEPS));
  if (!range.length) return;
  await change([file, "set", ...range.map(([key, value]) => `${key}=${value}`)]);
  if (state.file !== file || !range.every(([key, value]) => plot.spectrum?.own_range[key] === value)) return;     // not saved
  plot.reset();
  showWaysBack(true);
});
for (const [key, step] of Object.entries(GC_STEP)) {
  field(key, numeric(value => ["set", `${key}=${value}`], () => ["unset", key]), {
    step: () => step, put: (value, by) => Math.max(0, round(value, by)),
  });
}
field("bubble-name", text => plot.chosen === null ? null : namedPeak(plot.spectrum, plot.chosen, text));
$("again").addEventListener("click", () => change([state.file, ...plot.spectrum.requests?.solvent.length ? ["unset", "compounds", "solvent"] : ["peak", "auto"]]));
$("defaults").addEventListener("click", () => change([state.file, ...plot.spectrum.requests ? ["unset", ...plot.spectrum.requests.own]
  : ["peak", "auto", ...["threshold", "prominence", "distance"].flatMap(key => [`--${key}`, "default"])]]));
$("settings-toggle").addEventListener("click", () => {
  const open = $("settings-toggle").getAttribute("aria-expanded") !== "true";
  $("settings-toggle").setAttribute("aria-expanded", String(open));
  $("settings").hidden = !open;
});
$("more").addEventListener("click", () => { state.allChips = !state.allChips; drawChips(plot.spectrum); });

for (const input of $("baseline").querySelectorAll("input")) input.addEventListener("change", async () => {
  const points = plot.spectrum.cleanup.points;
  if (input.value === "anchors" && points.length < 2) {
    showChosen(true);
    notice("This spectrum is too short for a baseline through points.");
    return;
  }
  await keep(!input.value ? ["unset", "process.baseline"] : input.value !== "anchors" ? ["set", `process.baseline=${input.value}`]
    : ["set", "process.baseline=anchors", `process.baseline.anchors=${points.join(",")}`]);
  if (input.value === "anchors" && plot.spectrum?.cleanup?.steps.baseline?.method === "anchors") setPlacing(true);
});
field("windows", text => text ? ["set", `process.baseline.flat_windows=${text.replace(/[–−]/g, "-").replace(/\s/g, "")}`]
                              : ["unset", "process.baseline.flat_windows"]);
$("place").addEventListener("click", () => setPlacing(!plot.placing));
const stiffness = () => { const at = Number($("stiffness").value); return Number(`${at % 2 ? 3 : 1}e${Math.floor(at / 2)}`); };
const smoothing = () => { const at = Number($("smoothing").value); return at && 2 * at + 3; };
const smoothed = () => smoothing() ? ["set", `process.smooth=${smoothing()}`] : ["unset", "process.smooth"];
const stiffened = () => ["set", `process.baseline.lam=${stiffness().toExponential().replace("+", "")}`];
$("stiffness").addEventListener("input", () => { showStiffness(stiffness()); tryOut(stiffened()); });
$("stiffness").addEventListener("change", () => keep(stiffened()));
$("smoothing").addEventListener("input", () => { showSmoothing(smoothing()); tryOut(smoothed()); });
$("smoothing").addEventListener("change", () => keep(smoothed()));
$("spikes").addEventListener("change", () => keep($("spikes").checked ? ["set", "process.despike=on"] : ["unset", "process.despike"]));
$("original").addEventListener("change", () => { plot.original = $("original").checked; plot.draw(); });
$("cleanup-off").addEventListener("click", () => keep(["unset", "process"]));

function showMany(count) {
  const many = $("many"), most = Number(many.max);
  $("many-value").textContent = count >= most ? String(count) : `${count} of ${most}`;
  many.style.setProperty("--part", `${Math.min(count, most) / most * 100}%`);
}
// While it moves the plot shows the peaks it would leave; letting go saves it.
$("many").addEventListener("input", () => {
  const count = Number($("many").value);
  showMany(count);
  plot.tryPeaks(plot.spectrum.picker.found.slice(0, count).sort((a, b) => a - b));
});
$("many").addEventListener("change", () => {
  const count = Number($("many").value), all = count === plot.spectrum.picker.found.length;
  change([state.file, "peak", ...count ? ["auto", "--count", all ? "default" : String(count)] : ["clear"]]);
});

// ---- buttons and keys --------------------------------------------------------------------------------
for (const [id, zoom] of [["in", () => shown().zoomBy(ZOOM_PER_CLICK)], ["out", () => shown().zoomBy(1 / ZOOM_PER_CLICK)], ["whole", () => shown().reset()]]) {
  $(id).addEventListener("click", event => {
    if (shown().spectrum) zoom();
    if (event.detail) shown().svg.focus({preventScroll: true});      // clicked, not pressed: the next key is for the plot
  });
}
$("undo").addEventListener("click", () => history("undo"));
$("redo").addEventListener("click", () => history("redo"));
$("notice-close").addEventListener("click", () => notice());
$("remove").addEventListener("click", removePeak);
for (const [id, step] of [["left", -1], ["right", 1]]) $(id).addEventListener("click", event => {
  plot.nudge(step * (event.shiftKey ? FAST : 1));
  $("plot").focus({preventScroll: true});
});
$("plot").addEventListener("keydown", event => {
  if (event.key === "Escape") choosePeak(null);
  if ((event.key === "Delete" || event.key === "Backspace") && plot.chosen !== null) { event.preventDefault(); removePeak(); }
});
document.addEventListener("keydown", event => { if (event.key === "Escape" && plot.placing) setPlacing(false); });
// Safari leaves the keyboard with nobody after a click on a button: such a key is meant for the plot.
document.addEventListener("keydown", event => {
  if (event.target !== document.body || tab() === "figure" || document.querySelector("dialog[open]") || event.metaKey || event.ctrlKey || event.altKey || event.key === "Tab") return;
  shown().svg.focus({preventScroll: true});
  if (!shown().svg.dispatchEvent(new KeyboardEvent("keydown", {key: event.key, shiftKey: event.shiftKey, cancelable: true}))) event.preventDefault();
});
const inField = target => !state.slide && target?.matches?.("input[type=text]") && target.value !== target.dataset.saved;
document.addEventListener("keydown", event => {
  if (!(event.metaKey || event.ctrlKey) || event.altKey || document.querySelector("dialog[open]")) return;
  const typing = inField(event.target), key = event.key.toLowerCase(), which = key === "z" ? (event.shiftKey ? "redo" : "undo") : key === "y" ? "redo" : null;
  if (!which || typing) return;                  // the field's own undo
  event.preventDefault();
  history(which);
});
document.addEventListener("visibilitychange", () => { if (document.hidden) settled(); });

// ---- the apps for Mac and Windows (gui/ in the repository) ------------------------------------------------
// Their menus call this. True: it was done; false: there is nothing to do it to at the moment.
window.appCommand = async (name, file) => {
  if (!state.folder || document.querySelector("dialog[open]")) return false;
  if (name === "undo" || name === "redo") {
    if (inField(document.activeElement)) document.execCommand(name); else await history(name);
  } else if (["edit", "compare", "figure"].includes(name)) await showTab(name);
  else if (["in", "out", "whole", "export"].includes(name)) { if ($(name).disabled) return false; $(name).click(); }
  else if (name === "add") $("files").click();
  else if (name === "open") {
    const found = state.folder.spectra.find(s => s.file === file || s.file.endsWith(`/${file}`));
    if (!found) return false;
    await showTab("edit");
    await choose(found.file);
  } else return false;
  return true;
};
// Before the window closes: what is still on its way is saved. Answers whether an export is running.
window.appSettled = async () => {
  document.activeElement?.blur();
  await settled();
  await turn(() => {});
  return figure.exporting();
};

// ---- files dropped on the page --------------------------------------------------------------------------
let over = 0;
const hasFiles = event => event.dataTransfer?.types.includes("Files");
addEventListener("dragenter", event => { if (hasFiles(event)) { over++; $("drop").hidden = false; } });
addEventListener("dragleave", event => { if (hasFiles(event) && --over <= 0) { over = 0; $("drop").hidden = true; } });
addEventListener("dragover", event => { if (hasFiles(event)) event.preventDefault(); });
addEventListener("drop", event => {
  if (!hasFiles(event)) return;
  event.preventDefault();
  over = 0;
  $("drop").hidden = true;
  const folders = [...event.dataTransfer.items].filter(i => i.webkitGetAsEntry?.()?.isDirectory).map(i => i.getAsFile()?.name);
  addFiles([...event.dataTransfer.files], folders);
});
$("files").addEventListener("change", () => { addFiles([...$("files").files], []); $("files").value = ""; });
$("add").addEventListener("keydown", event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); $("files").click(); } });

async function addFiles(files, folders) {
  const {takes, max_bytes} = state.folder, trouble = [];
  let first = null;
  await settled();
  for (const file of files) {
    if (folders.includes(file.name)) { trouble.push(`${file.name} is a folder: drop the files in it.`); continue; }
    if (!takes.some(ending => file.name.toLowerCase().endsWith(ending))) { trouble.push(`${file.name} is not one of ${takes.join(", ")}.`); continue; }
    if (file.size > max_bytes) { trouble.push(`${file.name} is larger than ${max_bytes / 1e6} MB (irspec gui --max-file-size).`); continue; }
    try {
      const answer = await turn(() => ask(`/api/add?name=${encodeURIComponent(file.name)}`,
        {method: "POST", headers: {"Content-Type": "application/octet-stream"}, body: file}));
      if (!answer.added) trouble.push(`${file.name} is in the folder already.`);
      first ||= file.name;
    } catch (error) {
      if (error.stopped) { say(error.message); return; }
      trouble.push(error.message);
    }
  }
  if (first) {
    await load().catch(() => { state.stale = true; });
    const added = state.folder.spectra.find(s => s.file.endsWith(`/${first}`));
    if (added && !comparing()) await choose(added.file);
    else if (added && !state.compared.files.includes(added.file)) { await rest; compareToo(added.file); }
  }
  notice(trouble.join(" "));
}

// ---- loading, and following the disk ---------------------------------------------------------------
async function load() {
  const round = ++state.round, first = !state.folder;
  setFolder(await turn(() => ask("/api/folder")));
  state.stale = false;
  const {spectra} = state.folder, files = spectra.map(s => s.file);
  if (!files.includes(state.file)) state.file = (spectra.find(s => !s.note) || spectra[0])?.file ?? null;
  for (const file of [...state.spectra.keys()]) if (!files.includes(file)) state.spectra.delete(file);
  drawList();
  files.forEach(drawThumb);
  const wanted = state.file;
  const drawable = spectra.filter(s => !s.note).map(s => s.file);
  if (!drawable.includes(state.file)) showChosen();
  // The chosen one first, then the rest: they draw the small traces and open at once later.
  const waiting = [...drawable].sort((a, b) => (b === wanted) - (a === wanted)).map(file => turn(async () => {
    if (round !== state.round) return;           // a newer change is being loaded
    let answer;
    try {
      answer = await ask(`/api/spectrum?file=${encodeURIComponent(file)}`);
    } catch (error) {
      if (error.stopped) throw error;
      answer = {failed: error.message};
    }
    const again = state.spectra.has(file) && !state.spectra.get(file).failed;
    state.spectra.set(file, answer);
    drawThumb(file);
    if (comparing() ? state.compared.files.includes(file) : file === state.file) showChosen(!first && again);
  }));
  rest = Promise.all(waiting);
  rest.catch(() => {});                          // said by whoever waits for it
  await waiting[0];
}
let rest = Promise.resolve();

async function follow() {
  let wait = 1;
  for (;;) {
    try {
      if (state.stale) {
        await load();
        await rest;
        wait = state.folder.check_every;
        if (!wait) return;
      } else if (!document.hidden && !state.move && !state.slide) {
        await turn(async () => {
          if ((await ask("/api/revision")).revision !== state.folder.revision) state.stale = true;
        });
        if (state.stale) { state.last = null; continue; }
      }
    } catch (error) {
      say(error.message);
      if (error.stopped) return;
      state.stale = true;                         // e.g. a manifest half written: look again
    }
    await new Promise(done => setTimeout(done, wait * 1000));
  }
}

showReading(null);
follow();
