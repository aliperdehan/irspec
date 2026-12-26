// The page of `irspec gui`: asks for the folder's list and its spectra, and fills the three columns.
// Titles and names come from files, so they are only ever set as text, never as HTML.
import {Plot, ZOOM_PER_CLICK, make, number, peakText, thumbnail} from "/gui/plot.js";

const GROUPS = {ir: "IR", uvvis: "UV-Vis", gc: "GC", calibration: "Calibration"};
const THUMB = [54, 36];

const $ = id => document.getElementById(id);
const state = {folder: null, spectra: new Map(), file: null, round: 0};
const plot = new Plot($("plot"), whole => { $("whole").disabled = whole; });

async function ask(path) {
  let response;
  try {
    response = await fetch(path);
  } catch {
    const gone = new Error("irspec has stopped. Start it again in the terminal, then open the address it prints.");
    gone.stopped = true;
    throw gone;
  }
  const answer = await response.json();
  if (!response.ok) throw new Error(answer.error);
  return answer;
}

function say(text) {
  $("message").textContent = text || "";
  $("message").hidden = !text;
}

// ---- the list ------------------------------------------------------------------------------------
function drawList() {
  const {folder} = state, list = $("list"), groups = new Map();
  const count = folder.spectra.filter(s => s.kind !== "calibration").length;
  document.title = `${folder.name} – irspec`;
  $("folder").textContent = folder.name;
  $("count").textContent = count === 1 ? "1 spectrum" : `${count} spectra`;
  for (const item of folder.spectra) groups.set(item.kind, [...(groups.get(item.kind) || []), item]);
  const focused = document.activeElement?.dataset?.file;
  list.replaceChildren();
  for (const [kind, title] of Object.entries(GROUPS)) {
    if (!groups.has(kind)) continue;
    const heading = document.createElement("h2");
    heading.textContent = title;
    list.append(heading, ...groups.get(kind).map(listItem));
  }
  if (focused) button(focused)?.focus();
}

function listItem(item) {
  const node = document.createElement("button"), text = document.createElement("span");
  node.type = "button";
  node.className = item.note ? "item bare" : "item";
  node.dataset.file = item.file;
  node.title = item.file;
  if (item.file === state.file) node.setAttribute("aria-current", "true");
  text.textContent = item.title;
  node.append(make("svg", {viewBox: `0 0 ${THUMB.join(" ")}`, "aria-hidden": "true"}, make("path")), text);
  node.addEventListener("click", () => choose(item.file));
  return node;
}

const button = file => [...$("list").querySelectorAll("button")].find(b => b.dataset.file === file);

function drawThumb(file) {
  const spectrum = state.spectra.get(file);
  if (spectrum && !spectrum.failed) button(file)?.querySelector("path").setAttribute("d", thumbnail(spectrum, ...THUMB));
}

// ---- one spectrum --------------------------------------------------------------------------------
function choose(file) {
  state.file = file;
  for (const b of $("list").querySelectorAll("button")) {
    if (b.dataset.file === file) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  }
  showChosen();
}

function showChosen(keep = false) {
  const item = state.folder.spectra.find(s => s.file === state.file), spectrum = state.spectra.get(state.file);
  if (!item) {
    plot.show(null);
    $("panel").hidden = true;
    $("command").textContent = state.folder.command;
    say("No spectra here yet. Put .SPA, .jdx, .vspd or .RAW files in the folder and they appear.");
    return;
  }
  const trouble = item.note || spectrum?.failed;
  if (!spectrum && !trouble) return;            // on its way; what is on the screen stays until then
  say(trouble);
  plot.show(trouble ? null : spectrum, keep);
  $("panel").hidden = Boolean(trouble);
  $("command").textContent = (!trouble && spectrum.command) || state.folder.command;
  if (!trouble) drawPanel(spectrum);
}

const plain = (value, span) => number(value, Math.max(0, 2 - Math.floor(Math.log10(span)))).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
const range = ([a, b]) => `${plain(a, Math.abs(b - a))} to ${plain(b, Math.abs(b - a))}`;

function drawPanel(spectrum) {
  $("title").textContent = spectrum.title;
  $("range-x").textContent = range(spectrum.xlim);
  $("range-y").textContent = range(spectrum.limits);
  $("cleanup").hidden = !spectrum.correction;
  $("correction").textContent = spectrum.correction || "";
  $("warnings").replaceChildren(...(spectrum.process?.warnings || []).map(w => {
    const li = document.createElement("li");
    li.textContent = w.text;
    return li;
  }));
  $("peak-count").textContent = spectrum.peaks.length;
  $("peak-source").textContent = !spectrum.peaks.length ? "No peaks are labelled."
    : spectrum.peaks_from === "manifest.json" ? "" : spectrum.kind === "uvvis" ? "As stored in the file." : "Picked automatically.";
  const chips = spectrum.peaks.map((peak, i) => {
    const chip = document.createElement("button"), {value, name} = peakText(spectrum, i);
    chip.type = "button";
    chip.textContent = value;
    if (name) chip.append(document.createElement("br"), name);
    chip.setAttribute("aria-pressed", String(plot.chosen === i));
    chip.addEventListener("click", () => {
      plot.choose(plot.chosen === i ? null : i);
      chips.forEach((c, n) => c.setAttribute("aria-pressed", String(plot.chosen === n)));
    });
    return chip;
  });
  const leftToRight = spectrum.xlim[0] > spectrum.xlim[1] ? [...chips].reverse() : chips;
  $("peaks").replaceChildren(...leftToRight);
}

// ---- loading, and following the disk ---------------------------------------------------------------
async function load() {
  const round = ++state.round, first = !state.folder;
  state.folder = await ask("/api/folder");
  const order = Object.keys(GROUPS);             // as listed: by kind, then in the manifest's order
  state.folder.spectra.sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
  const {spectra} = state.folder, files = spectra.map(s => s.file);
  if (!files.includes(state.file)) state.file = (spectra.find(s => !s.note) || spectra[0])?.file ?? null;
  for (const file of [...state.spectra.keys()]) if (!files.includes(file)) state.spectra.delete(file);
  drawList();
  files.forEach(drawThumb);
  const wanted = state.file;
  const drawable = spectra.filter(s => !s.note).map(s => s.file);
  if (!drawable.includes(state.file)) showChosen();
  // The chosen one first, then the rest one by one: they draw the small traces and open at once later.
  for (const file of [...drawable].sort((a, b) => (b === wanted) - (a === wanted))) {
    let answer;
    try {
      answer = await ask(`/api/spectrum?file=${encodeURIComponent(file)}`);
    } catch (error) {
      if (error.stopped) throw error;
      answer = {failed: error.message};
    }
    if (round !== state.round) return;           // a newer change is being loaded
    const again = state.spectra.has(file) && !state.spectra.get(file).failed;
    state.spectra.set(file, answer);
    drawThumb(file);
    if (file === state.file) showChosen(!first && again);
  }
}

async function follow() {
  let revision = null, wait = 1;
  for (;;) {
    try {
      if (revision === null) {
        await load();
        revision = state.folder.revision;
        wait = state.folder.check_every;
        if (!wait) return;
      } else if (!document.hidden) {
        const now = (await ask("/api/revision")).revision;
        if (now !== revision) { revision = null; continue; }
      }
    } catch (error) {
      say(error.message);
      if (error.stopped) return;
      revision = "";                              // e.g. a manifest half written: look again
    }
    await new Promise(done => setTimeout(done, wait * 1000));
  }
}

$("in").addEventListener("click", () => plot.spectrum && plot.zoomBy(ZOOM_PER_CLICK));
$("out").addEventListener("click", () => plot.spectrum && plot.zoomBy(1 / ZOOM_PER_CLICK));
$("whole").addEventListener("click", () => plot.spectrum && plot.reset());
follow();
