// The Figure tab and Export. Both have irspec run a command beside the page and ask how it stands: TeX
// takes seconds, and Safari gives up a request that is not answered within a minute.

import {picture, png} from "/gui/picture.js";

const ASK_EVERY = 250;            // ms between two questions about a running command
const FORMATS = {pdf: "PDF", png: "PNG", tiff: "TIFF", svg: "SVG", "svg-text": "SVG, editable text", source: "TeX source"};
// The plot of the Edit tab, which needs no program at all.
const WINDOW = {id: "window", name: "Window", formats: ["png", "svg"], shows: false};
const FIRST = ["pdf", "png"];     // ticked at first
const $ = id => document.getElementById(id);

// `page`: ask(path), post(path, body), file(), folder(), mayDraw() for a spectrum without trouble,
// sortFirst() asks before loose files are sorted, settled() saves what is on its way, reload(), say(text),
// spectra() that can be drawn, plot() as it stands on the screen, comparison(): {files, layout, labels} in
// the Compare tab, otherwise null.
export function figures(page) {
  let on = false, by = null, wanted = null, running = [], shown = null;
  const drawers = () => [WINDOW, ...page.folder().drawers], drawer = id => drawers().find(d => d.id === id);

  // The answer of a command that was started, when it has ended; null once `still()` says nobody waits.
  async function ended(job, still) {
    while (job.state === "running") {
      await new Promise(done => setTimeout(done, ASK_EVERY));
      if (!still()) return null;
      job = await page.ask(`/api/job?id=${job.id}`);
    }
    return still() ? job : null;
  }

  function radios(box, name, items, checked, changed) {
    box.replaceChildren(...items.map(({id, name: text}) => {
      const label = document.createElement("label"), input = document.createElement("input"), span = document.createElement("span");
      Object.assign(input, {type: "radio", name, value: id, checked: id === checked});
      input.addEventListener("change", () => changed(id));
      span.textContent = text;
      label.append(input, span);
      return label;
    }));
    box.style.setProperty("--many", items.length);
  }

  // ---- the tab ----------------------------------------------------------------------------------
  function tell(text, busy = false, bad = false) {
    $("figure-state").textContent = text;
    $("figure-state").className = busy ? "busy" : bad ? "bad" : "";
  }

  // Ask for the figure as things stand now. While TeX draws, Python's stands in for it: the same figure,
  // but for the spacing of the y ticks.
  async function show() {
    if (!on) return;
    const file = page.file(), can = page.mayDraw(), key = can ? JSON.stringify([by, file, page.folder().revision]) : null;
    if (key === wanted) return;
    wanted = key;
    for (const job of running.splice(0)) page.post("/api/stop", {id: job}).catch(() => {});
    if (shown !== file) { $("paper").replaceChildren(); shown = null; }
    $("paper").classList.add("old");
    $("figure").hidden = !can;
    if (!can) return;
    const still = () => wanted === key, name = drawer(by).name, stand = by === "tex" && drawer("matplotlib")?.shows;
    let final = false;
    tell(`Drawing with ${name}…`, true);
    const draw = async (with_, last) => {
      const job = await page.post("/api/figure", {file, by: with_});
      if (!still()) { page.post("/api/stop", {id: job.id}).catch(() => {}); return; }
      if (last) page.command(job.command);
      if (job.state === "running") running.push(job.id);
      const answer = await ended(job, still);
      if (!answer || final) return;
      if (answer.state !== "done") {
        if (last) { final = true; tell(answer.error || "It was stopped.", false, true); }
        return;
      }
      const pages = await Promise.all(answer.files.map(async (made, n) => {
        const image = new Image();
        image.src = `/made?id=${answer.id}&n=${n}`;
        image.alt = `The figure ${made.name}`;
        await image.decode();
        return image;
      }));
      if (!still() || final) return;
      final = last;
      $("paper").replaceChildren(...pages);
      $("paper").classList.remove("old");
      shown = file;
      if (last) tell("Click the page to enlarge it.");
      else tell("TeX is still drawing. Until then this is Python's version.", true);
    };
    const failed = error => { if (still()) { final = true; tell(error.message, false, true); } };
    await Promise.all([draw(by, true).catch(failed), stand ? draw("matplotlib", false).catch(() => {}) : null]);
  }

  function turn(to) {
    on = to;
    if (!to) { for (const job of running.splice(0)) page.post("/api/stop", {id: job}).catch(() => {}); wanted = null; return; }
    by ||= page.folder().drawers.find(d => d.shows).id;
    radios($("drawers"), "drawer", page.folder().drawers.filter(d => d.shows), by, id => { by = id; show(); });
    show();
  }
  // The page as large as it is printed, and back.
  $("paper").addEventListener("click", () => $("paper").classList.toggle("large"));

  // ---- Export -------------------------------------------------------------------------------------
  const chosen = new Set(FIRST);
  let compared = null;            // what the open dialog is about: a comparison, or null
  let with_ = null, busy = null, asked = 0, forced = false;
  const every = () => !compared && document.querySelector("#which input:checked").value === "all";
  const choice = () => compared ? drawers().filter(d => ["window", "tex"].includes(d.id)) : drawers();
  const wish = () => ({...compared && {compare: compared}, file: page.file(), all: every(), by: with_, dpi: dpi(),
                       formats: drawer(with_).formats.filter(f => chosen.has(f) && !(every() && with_ === "tex" && f === "source"))});

  const dpi = () => Number($("dpi").value), badDpi = () => chosen.has("png") && (!Number.isInteger(dpi()) || dpi() < 1);

  function trouble(text) { $("export-trouble").textContent = text || ""; $("export-trouble").hidden = !text; }

  // What the choices mean: the command, the folder, and what comes along with a whole session.
  async function describe() {
    const all = every(), tex = with_ === "tex", own = with_ === "window", {formats} = drawer(with_), mine = ++asked;
    $("formats").replaceChildren(...formats.map(format => {
      const label = document.createElement("label"), input = document.createElement("input"), given = all && tex && ["pdf", "source"].includes(format);
      Object.assign(input, {type: "checkbox", value: format, checked: given || chosen.has(format), disabled: given});
      input.addEventListener("change", () => { chosen[input.checked ? "add" : "delete"](format); describe(); });
      label.append(input, ` ${FORMATS[format]}`);
      return label;
    }));
    $("dpi-row").hidden = !["png", "tiff"].some(f => chosen.has(f) && formats.includes(f));
    $("call-row").hidden = !tex || !(compared || page.mayDraw());
    $("export-same").hidden = $("export-command").hidden = own;
    $("export-copy").hidden = !own || all;
    $("export-copy").textContent = "Copy picture";
    $("export-also").textContent = own ? (all ? "Each spectrum as Edit shows it at first, in light colours." : "Just as you see it, in light colours.") : !all ? "" : tex ? "One PDF for all, a picture of each, and the Markdown and the CSVs with it."
      : "A file for each spectrum, and the Markdown and the CSVs with it.";
    if (own) {
      const none = !formats.some(f => chosen.has(f));
      $("export-into").textContent = `${page.folder().name}/figures/window/`;
      trouble(none ? "Choose at least one format." : badDpi() ? "The resolution must be a whole number above 0." : "");
      $("export-go").disabled = none || badDpi();
      $("export-copy").disabled = !Number.isInteger(dpi()) || dpi() < 1;
      return;
    }
    try {
      const {commands, into} = await page.post("/api/export", {...wish(), only_say: true});
      if (mine !== asked) return;
      $("export-into").textContent = into;
      $("export-command").textContent = commands.join("\n");
      trouble();
      $("export-go").disabled = false;
    } catch (error) {
      if (mine !== asked) return;
      trouble(error.message);
      $("export-go").disabled = true;
    }
  }

  // form: choosing; running: `state` says so; ended: the list of files.
  function stage(name, text = "") {
    $("export-form").hidden = name !== "form";
    $("export-state").hidden = !text;
    $("export-state").textContent = text;
    $("export-state").className = name === "running" ? "busy" : "";
    $("made").hidden = name !== "ended";
    $("export-go").hidden = name !== "form";
    if (name !== "form") $("export-copy").hidden = true;
    $("export-close").textContent = name === "form" ? "Cancel" : name === "running" ? "Stop" : "Done";
  }

  async function open() {
    await page.settled();
    compared = page.comparison();
    const many = page.folder().spectra.length, able = Boolean(compared) || page.mayDraw();
    with_ = on ? by : choice().some(d => d.id === with_) ? with_ : "window";    // what one looks at, else what was taken last
    $("which-all").textContent = `All ${many}`;
    $("which").hidden = many < 2 || !able || Boolean(compared);
    // What cannot be drawn leaves only the whole folder to export; the next one is itself again.
    if (!able || forced) document.querySelector(`#which [value=${able ? "one" : "all"}]`).checked = true;
    forced = !able;
    $("by-name").hidden = $("by").hidden = choice().length < 2;
    radios($("by"), "by", choice(), with_, id => { with_ = id; describe(); });
    $("call-row").open = false;
    stage("form");
    describe();
    $("export-ask").showModal();
  }

  // The window's own pictures, one file after the other. Stop ends it after the one being made.
  async function own() {
    const now = page.plot(), {all, formats} = wish(), files = [];
    const list = all ? (await page.spectra()).map(spectrum => ({spectrum, view: null, original: now.original})) : [now];
    busy = "own";
    stage("running", "Writing…");
    for (const what of list) {
      const svg = await picture(what, now.size), {view} = what, spectrum = what.spectrum || what.compared.list[0];
      const name = what.compared ? `compare=${encodeURIComponent(JSON.stringify(compared.files))}` : `file=${encodeURIComponent(spectrum.file)}`;
      const part = view ? `&part=${view.x.map(v => Number(v.toFixed(spectrum.kind === "gc" ? 2 : 0))).join("-")}` : "";
      for (const format of formats) {
        if (busy !== "own") return {state: "stopped"};
        const body = format === "svg" ? new Blob([svg]) : await png(svg, now.size, dpi());
        const made = await page.ask(`/api/picture?${name}&as=${format}${part}`,
          {method: "POST", headers: {"Content-Type": "application/octet-stream"}, body});
        files.push({...made.files[0], id: made.id});
      }
    }
    return {state: "done", files};
  }

  async function copy() {
    const now = page.plot(), button = $("export-copy");
    try {
      // Safari allows it only within the click, so the picture is promised and made afterwards.
      const made = picture(now, now.size).then(svg => png(svg, now.size, dpi()));
      await navigator.clipboard.write([new ClipboardItem({"image/png": made})]);
      button.textContent = "Copied";
    } catch (error) {
      trouble(`It could not be copied (${error.message}). Export writes it into the folder.`);
    }
  }

  async function go() {
    trouble();
    $("export-go").disabled = true;
    let answer;
    if (with_ === "window") {
      try { answer = await own(); } catch (error) { answer = {state: "failed", error: error.message}; }
      end(answer);
      return;
    }
    try {
      const body = {...wish(), revision: page.folder().revision};
      if (body.all && page.folder().setup.moves.length) {
        if (!await page.sortFirst()) { $("export-go").disabled = false; return; }
        body.file_first = true;
      }
      const job = await page.post("/api/export", body);
      busy = job.id;
      stage("running", body.all ? "Writing the figures of the folder…" : "Writing…");
      answer = await ended(job, () => true);
      if (body.all) await page.reload();
    } catch (error) {
      answer = {state: "failed", error: error.message};
    }
    end(answer);
  }

  function end(answer) {
    busy = null;
    if (answer.state !== "done") {
      stage("form");
      trouble(answer.state === "stopped" ? "It was stopped. Some files may be written already." : answer.error);
      $("export-go").disabled = false;
      return;
    }
    const count = answer.files.length;
    stage("ended", `${count === 1 ? "1 file" : `${count} files`} in ${page.folder().name}/`);
    $("made").replaceChildren(...answer.files.map(({name, opens, id = answer.id}, i) => {
      const li = document.createElement("li"), a = document.createElement(opens ? "a" : "span");
      a.textContent = opens ? name : `${name}/`;
      if (opens) Object.assign(a, {href: `/made?id=${id}&n=${id === answer.id ? i : 0}&file=${encodeURIComponent(name)}`, target: "_blank", rel: "noopener"});
      li.append(a);
      return li;
    }));
    $("export-close").focus();
  }

  $("export").addEventListener("click", () => open().catch(error => page.say(error.message)));
  for (const input of document.querySelectorAll("#which input")) input.addEventListener("change", describe);
  $("dpi").addEventListener("input", describe);
  $("dpi").addEventListener("keydown", event => { if (event.key === "Enter") { event.preventDefault(); if (!$("export-go").disabled) go(); } });
  $("export-go").addEventListener("click", go);
  $("export-copy").addEventListener("click", copy);
  // While it runs, Stop and Escape end the command and leave the dialog open to say so.
  const stop = event => { if (busy) { event.preventDefault(); if (busy === "own") busy = "stop"; else page.post("/api/stop", {id: busy}).catch(() => {}); } };
  $("export-close").addEventListener("click", stop);
  $("export-ask").addEventListener("cancel", stop);
  $("call-row").addEventListener("toggle", async () => {
    if (!$("call-row").open) return;
    $("call").textContent = "…";
    $("copy").textContent = "Copy";
    try { $("call").textContent = (await (compared ? page.post("/api/call", {compare: compared}) : page.ask(`/api/call?file=${encodeURIComponent(page.file())}`))).call; }
    catch (error) { $("call").textContent = error.message; }
  });
  $("copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("call").textContent); $("copy").textContent = "Copied"; }
    catch { getSelection().selectAllChildren($("call")); $("copy").textContent = "Selected: copy it now"; }
  });

  return {show, turn, exporting: () => Boolean(busy)};
}
