// The Figure tab and Export. Both have irspec run a command beside the page and ask how it stands: TeX
// takes seconds, and Safari gives up a request that is not answered within a minute.

const ASK_EVERY = 250;            // ms between two questions about a running command
const FORMATS = {pdf: "PDF", png: "PNG", tiff: "TIFF", svg: "SVG", "svg-text": "SVG, editable text", source: "TeX source"};
const FIRST = ["pdf", "png"];     // ticked at first
const $ = id => document.getElementById(id);

// `page`: ask(path), post(path, body), file(), folder(), mayDraw() for a spectrum without trouble,
// sortFirst() asks before loose files are sorted, settled() saves what is on its way, reload(), say(text).
export function figures(page) {
  let on = false, by = null, wanted = null, running = [], shown = null;
  const drawer = id => page.folder().drawers.find(d => d.id === id);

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
    by ||= page.folder().drawers.find(d => d.shows)?.id;
    if (!by) {
      $("figure").hidden = false;
      tell("Nothing here can draw the figure: install TeX with poppler, or matplotlib (pip install matplotlib).", false, true);
      return;
    }
    radios($("drawers"), "drawer", page.folder().drawers.filter(d => d.shows), by, id => { by = id; show(); });
    show();
  }
  // The page as large as it is printed, and back.
  $("paper").addEventListener("click", () => $("paper").classList.toggle("large"));

  // ---- Export -------------------------------------------------------------------------------------
  const chosen = new Set(FIRST);
  let with_ = null, busy = null, asked = 0, forced = false;
  const every = () => document.querySelector("#which input:checked").value === "all";
  const wish = () => ({file: page.file(), all: every(), by: with_, dpi: Number($("dpi").value),
                       formats: drawer(with_).formats.filter(f => chosen.has(f) && !(every() && with_ === "tex" && f === "source"))});

  function trouble(text) { $("export-trouble").textContent = text || ""; $("export-trouble").hidden = !text; }

  // What the choices mean: the command, the folder, and what comes along with a whole session.
  async function describe() {
    const all = every(), tex = with_ === "tex", {formats} = drawer(with_), mine = ++asked;
    $("formats").replaceChildren(...formats.map(format => {
      const label = document.createElement("label"), input = document.createElement("input"), given = all && tex && ["pdf", "source"].includes(format);
      Object.assign(input, {type: "checkbox", value: format, checked: given || chosen.has(format), disabled: given});
      input.addEventListener("change", () => { chosen[input.checked ? "add" : "delete"](format); describe(); });
      label.append(input, ` ${FORMATS[format]}`);
      return label;
    }));
    $("dpi-row").hidden = !["png", "tiff"].some(f => chosen.has(f) && formats.includes(f));
    $("export-also").textContent = !all ? "" : tex ? "One PDF for all, a picture of each, and the Markdown and the CSVs with it."
      : "A file for each spectrum, and the Markdown and the CSVs with it.";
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
    $("export-close").textContent = name === "form" ? "Cancel" : name === "running" ? "Stop" : "Done";
  }

  async function open() {
    await page.settled();
    const {drawers, spectra} = page.folder(), many = spectra.length, able = page.mayDraw();
    with_ = drawers.some(d => d.id === (with_ || by)) ? with_ || by : drawers.find(d => d.shows)?.id || drawers[0].id;
    $("which-all").textContent = `All ${many}`;
    $("which").hidden = many < 2 || !able;
    // What cannot be drawn leaves only the whole folder to export; the next one is itself again.
    if (!able || forced) document.querySelector(`#which [value=${able ? "one" : "all"}]`).checked = true;
    forced = !able;
    $("by-name").hidden = $("by").hidden = drawers.length < 2;
    radios($("by"), "by", drawers, with_, id => { with_ = id; describe(); });
    $("call-row").hidden = !able;
    $("call-row").open = false;
    stage("form");
    describe();
    $("export-ask").showModal();
  }

  async function go() {
    trouble();
    $("export-go").disabled = true;
    let answer;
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
      answer = {state: "failed", error: error.message, files: []};
    }
    busy = null;
    if (answer.state !== "done") {
      stage("form");
      trouble(answer.state === "stopped" ? "It was stopped. Some files may be written already." : answer.error);
      $("export-go").disabled = false;
      return;
    }
    const count = answer.files.length;
    stage("ended", `${count === 1 ? "1 file" : `${count} files`} in ${page.folder().name}/`);
    $("made").replaceChildren(...answer.files.map(({name, opens}, n) => {
      const li = document.createElement("li"), a = document.createElement(opens ? "a" : "span");
      a.textContent = opens ? name : `${name}/`;
      if (opens) Object.assign(a, {href: `/made?id=${answer.id}&n=${n}`, target: "_blank", rel: "noopener"});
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
  // While it runs, Stop and Escape end the command and leave the dialog open to say so.
  const stop = event => { if (busy) { event.preventDefault(); page.post("/api/stop", {id: busy}).catch(() => {}); } };
  $("export-close").addEventListener("click", stop);
  $("export-ask").addEventListener("cancel", stop);
  $("call-row").addEventListener("toggle", async () => {
    if (!$("call-row").open) return;
    $("call").textContent = "…";
    $("copy").textContent = "Copy";
    try { $("call").textContent = (await page.ask(`/api/call?file=${encodeURIComponent(page.file())}`)).call; }
    catch (error) { $("call").textContent = error.message; }
  });
  $("copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("call").textContent); $("copy").textContent = "Copied"; }
    catch { getSelection().selectAllChildren($("call")); $("copy").textContent = "Selected: copy it now"; }
  });

  return {show, turn};
}
