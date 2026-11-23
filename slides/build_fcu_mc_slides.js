const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const { MdMemory, MdDeveloperBoard } = require("react-icons/md");
const { TbPlane, TbDrone, TbNavigation } = require("react-icons/tb");

const NAVY = "0A0F24", CARD = "121A36", LINE = "3A4570", ORANGE = "F2591E",
  WHITE = "FFFFFF", MUTED = "AEB6D3", ROWA = "131B38", ROWB = "0E1530";

async function icon(Comp, color = "#7FA3FF") {
  const svg = RDS.renderToStaticMarkup(React.createElement(Comp, { color, size: 512 }));
  const buf = await sharp(Buffer.from(svg)).resize(512, 512).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

function frame(pres, s, title, subtitle) {
  s.background = { color: NAVY };
  s.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0.35, w: 0.55, h: 0.12, fill: { color: ORANGE }, line: { color: ORANGE }, objectName: "Corner mark" });
  s.addText(title, { x: 0.6, y: 0.45, w: 10, h: 0.8, fontSize: 36, bold: true, color: WHITE, margin: 0, isTextBox: true, objectName: "Title" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: 1.3, w: 0.9, h: 0.08, fill: { color: ORANGE }, line: { color: ORANGE }, objectName: "Title mark" });
  if (subtitle) s.addText(subtitle, { x: 0.6, y: 1.5, w: 10, h: 0.35, fontSize: 12, color: MUTED, charSpacing: 4, margin: 0, isTextBox: true });
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
  pres.theme = { headFontFace: "Arial", bodyFontFace: "Arial" };
  pres.title = "Flight Control Units and Mission Computers";

  // ---------- Slide 1: three FCU types ----------
  const s1 = pres.addSlide();
  frame(pres, s1, "Flight Control Units", null);
  const fcus = [
    { name: "FCU Type 1", icon: await icon(TbPlane) },
    { name: "FCU Type 2", icon: await icon(TbDrone) },
    { name: "FCU Type 3", icon: await icon(TbNavigation) },
  ];
  const specs = ["Platform", "Processor / Redundancy", "Sensors (IMU / GNSS / ADC)", "Interfaces", "Mass", "Dimensions (L × W × H)", "Status"];
  const cw = 3.85, gap = 0.4, x0 = (13.333 - (3 * cw + 2 * gap)) / 2;
  fcus.forEach((f, i) => {
    const x = x0 + i * (cw + gap);
    s1.addImage({ data: f.icon, x: x + cw / 2 - 0.55, y: 1.45, w: 1.1, h: 1.1, altText: f.name + " icon (placeholder for product image)" });
    s1.addShape(pres.shapes.RECTANGLE, { x, y: 2.7, w: cw, h: 0.08, fill: { color: ORANGE }, line: { color: ORANGE } });
    s1.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.05, y: 2.95, w: cw - 0.1, h: 4.2, rectRadius: 0.2, fill: { color: CARD }, line: { color: LINE, width: 1 }, objectName: f.name + " card" });
    s1.addText(f.name, { x: x + 0.3, y: 3.05, w: cw - 0.6, h: 0.5, fontSize: 22, bold: true, color: ORANGE, margin: 0, isTextBox: true });
    const runs = [];
    specs.forEach((label, k) => {
      runs.push({ text: label, options: { fontSize: 10, color: MUTED, breakLine: true } });
      runs.push({ text: "TBD", options: { fontSize: 15, bold: true, color: WHITE, breakLine: k < specs.length - 1, paraSpaceAfter: 5 } });
    });
    s1.addText(runs, { x: x + 0.3, y: 3.6, w: cw - 0.6, h: 3.45, valign: "top", margin: 0, isTextBox: true });
  });

  // ---------- Slide 2: two mission computers ----------
  const s2 = pres.addSlide();
  frame(pres, s2, "MISSION COMPUTER PORTFOLIO", "COMPARATIVE SPECIFICATIONS");
  const rows = ["Processor", "Memory / Storage", "I/O interfaces", "Operating system / RTOS", "Input power", "Mass", "Dimensions (L × W × H)", "Operating temperature", "Environmental qualification", "Status", "Platform"];
  const hdr = (t) => ({ text: t, options: { fill: { color: ORANGE }, color: WHITE, bold: true, fontSize: 18, align: "center", valign: "middle" } });
  const table = [[{ text: "SPECIFICATIONS", options: { color: WHITE, bold: true, fontSize: 13, valign: "middle", fill: { color: NAVY } } }, hdr("Mission Computer 1"), hdr("Mission Computer 2")]];
  rows.forEach((r, k) => {
    const fill = { color: k % 2 ? ROWB : ROWA };
    table.push([
      { text: r, options: { color: MUTED, fontSize: 12, fill, valign: "middle" } },
      { text: "TBD", options: { color: WHITE, fontSize: 12, align: "center", fill, valign: "middle" } },
      { text: "TBD", options: { color: WHITE, fontSize: 12, align: "center", fill, valign: "middle" } },
    ]);
  });
  s2.addTable(table, { x: 0.6, y: 2.0, w: 12.1, colW: [3.7, 4.2, 4.2], rowH: [0.45, ...rows.map(() => 0.3)], border: { type: "solid", pt: 1, color: NAVY }, fontFace: "Arial", margin: [0, 0.12, 0, 0.12] });
  const imgY = 2.0 + 0.45 + rows.length * 0.3 + 0.2;
  s2.addShape(pres.shapes.LINE, { x: 0.6, y: imgY, w: 12.1, h: 0, line: { color: ORANGE, width: 2 } });
  s2.addText("IMAGES", { x: 0.6, y: imgY + 0.15, w: 3, h: 0.3, fontSize: 11, bold: true, color: MUTED, charSpacing: 4, margin: 0, isTextBox: true });
  const mcIcons = [await icon(MdDeveloperBoard), await icon(MdMemory)];
  ["Mission Computer 1", "Mission Computer 2"].forEach((n, i) => {
    const cx = 0.6 + 3.7 + i * 4.2 + 2.1;
    s2.addImage({ data: mcIcons[i], x: cx - 0.35, y: imgY + 0.12, w: 0.7, h: 0.7, altText: n + " icon (placeholder for product image)" });
    s2.addText(n, { x: cx - 1.5, y: imgY + 0.82, w: 3, h: 0.25, fontSize: 10, bold: true, color: WHITE, align: "center", margin: 0, isTextBox: true });
  });

  await pres.writeFile({ fileName: process.argv[2] });
})();
