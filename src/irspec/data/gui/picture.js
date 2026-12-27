// The plot of the Edit tab as a picture of its own: what one sees, without the handles, in light colours, and
// complete, with its colours and its font inside. An SVG stays sharp and can be changed in other programs.
import {Comparison} from "/gui/compare.js";
import {Plot, make} from "/gui/plot.js";

const FONT = "/fonts/STIXTwoText-Regular.ttf", NAME = "STIX Two Text", ITALIC = "/fonts/STIXTwoText-Italic.ttf";
const INCH = 96;                  // CSS pixels: what a resolution in dpi is counted from
const PAINT = ["fill", "stroke", "stop-color"];
const KEEP = ["stroke-width", "stroke-dasharray", "stroke-linejoin", "font-size", "font-style"];
const nobody = {view() {}, place() {}, pointer() {}};

const fonts = {};
const font = path => fonts[path] ||= fetch(path).then(r => r.blob()).then(blob => new Promise((done, failed) => {
  const reader = new FileReader();
  reader.onload = () => done(reader.result.replace(/^data:[^,]*,/, "data:font/ttf;base64,"));
  reader.onerror = failed;
  reader.readAsDataURL(blob);
}));

// Older programs do not know rgba(): the colour and how opaque it is are two attributes.
function paint(node, name, value, more) {
  const parts = value.match(/^rgba?\(([^)]+)\)$/)?.[1].split(/[\s,/]+/).filter(Boolean).map(Number);
  if (!parts) { node.setAttribute(name, value.replace(/^url\(["']?[^#]*(#[^"')]+)["']?\)$/, "url($1)")); return; }
  const [r, g, b, a = 1] = parts, opacity = a * more;
  node.setAttribute(name, `#${[r, g, b].map(v => Math.round(v).toString(16).padStart(2, "0")).join("")}`);
  if (opacity < 1) node.setAttribute(name === "stop-color" ? "stop-opacity" : `${name}-opacity`, String(Number(opacity.toFixed(3))));
}

// `spectrum`, with or without the `original` trace, or `compared`: {list, stacked, labelled}. `view`: the
// part of it to show, or null for the whole.
export async function picture({spectrum, original, compared, view}, size) {
  const svg = make("svg", {class: "plot light picture"});
  svg.style.width = `${size.width}px`;
  svg.style.height = `${size.height}px`;
  document.body.append(svg);
  try {
    const plot = compared ? new Comparison(svg, nobody) : new Plot(svg, nobody);
    plot.bare = true;
    if (compared) plot.compare(compared.list, compared);
    else { plot.original = original; plot.show(spectrum); }
    if (view) { plot.view = {x: [...view.x], y: [...view.y]}; plot.draw(); }
    const slanted = [...svg.querySelectorAll("text")].some(t => getComputedStyle(t).fontStyle === "italic");
    for (const node of svg.querySelectorAll("path, line, rect, circle, text, stop")) {
      if (node.closest("clipPath")) continue;
      const style = getComputedStyle(node), stop = node.localName === "stop";
      for (const name of PAINT) {
        if ((name === "stop-color") !== stop) continue;
        const value = style.getPropertyValue(name);
        paint(node, name, value, Number(style.getPropertyValue(stop ? "stop-opacity" : `${name}-opacity`)));
      }
      if (stop) { node.removeAttribute("class"); continue; }
      const text = node.localName === "text";
      for (const name of KEEP) if (text || !name.startsWith("font")) {
        const value = style.getPropertyValue(name);
        if (!["", "none", "normal", "miter"].includes(value)) node.setAttribute(name, value.replace(/px/g, ""));
      }
      if (text) {
        node.setAttribute("font-family", `'${NAME}', 'Times New Roman', serif`);
        if (node.getAttribute("stroke") !== "none") {       // the halo as a text of its own below: not every program can paint it first
          const halo = node.cloneNode(true);
          halo.setAttribute("fill", node.getAttribute("stroke"));
          halo.setAttribute("aria-hidden", "true");
          node.before(halo);
          for (const name of ["stroke-width", "stroke-linejoin"]) node.removeAttribute(name);
          node.setAttribute("stroke", "none");
        }
      }
      if (node.getAttribute("stroke") === "none") node.removeAttribute("stroke-width");
      node.removeAttribute("class");
    }
    for (const node of svg.querySelectorAll("[class], [data-i]")) { node.removeAttribute("class"); node.removeAttribute("data-i"); }
    // Out of the page before anything is waited for: a plot that is still in it may draw itself again.
    const {width, height} = size, style = make("style"), whole = make("svg", {width, height, viewBox: `0 0 ${width} ${height}`},
      make("title", {}, plot.spectrum.title), style, make("rect", {width, height, fill: "#ffffff"}), ...svg.childNodes);
    const faces = await Promise.all([[FONT, "normal"], ...slanted ? [[ITALIC, "italic"]] : []].map(
      async ([path, style]) => `@font-face{font-family:'${NAME}';font-style:${style};src:url(${await font(path)})}`));
    style.append(faces.join(""));
    return `<?xml version="1.0" encoding="UTF-8"?>\n${new XMLSerializer().serializeToString(whole)}\n`;
  } finally {
    svg.remove();
  }
}

export async function png(svg, {width, height}, dpi) {
  const image = new Image(), canvas = document.createElement("canvas"), scale = dpi / INCH;
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  await image.decode();
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const context = canvas.getContext("2d");
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  if (navigator.vendor.startsWith("Apple")) {      // Safari draws once before the font inside is ready
    await new Promise(done => setTimeout(done, 100));
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
  }
  const blob = await new Promise(done => canvas.toBlob(done, "image/png"));
  if (!blob) throw new Error("The browser cannot make a picture that large. Choose a lower resolution.");
  return withDpi(blob, dpi);
}

// A PNG says how large it is to be printed in a chunk (pHYs) that browsers leave out; Word goes by it.
async function withDpi(blob, dpi) {
  const old = new Uint8Array(await blob.arrayBuffer()), chunk = new Uint8Array(21), view = new DataView(chunk.buffer);
  const per = Math.round(dpi / 0.0254);
  view.setUint32(0, 9);
  chunk.set([0x70, 0x48, 0x59, 0x73], 4);
  view.setUint32(8, per);
  view.setUint32(12, per);
  chunk[16] = 1;
  let crc = ~0;
  for (const byte of chunk.subarray(4, 17)) {
    crc ^= byte;
    for (let k = 0; k < 8; k++) crc = crc >>> 1 ^ (crc & 1 ? 0xEDB88320 : 0);
  }
  view.setUint32(17, ~crc >>> 0);
  const at = 33;                                    // after the signature and IHDR
  return new Blob([old.subarray(0, at), chunk, old.subarray(at)], {type: "image/png"});
}
