// The same letter with programs in JavaScript. It takes the text from the web page that make.py wrote.
const fs = require("fs");
const [how, name] = process.argv.slice(2);
const html = fs.readFileSync("letter.html", "utf8");
const all = (t) => [...html.matchAll(new RegExp(`<${t}>(.*?)</${t}>`, "g"))].map((m) => m[1]);
const lines = [...all("h1"), ...all("p")];
const rows = all("tr").map((r) => [...r.matchAll(/<td>(.*?)<\/td>/g)].map((m) => m[1]));
const sans = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf";
(async () => {
  if (how.startsWith("pdfkit")) {
    const d = new (require("pdfkit"))();
    d.pipe(fs.createWriteStream(name));
    if (how === "pdfkit-font") d.font(sans);
    for (const l of lines) d.text(l).moveDown();
    for (const r of rows) { const y = d.y; r.forEach((c, i) => d.text(c, 72 + i * 150, y)); }
    d.end();
  } else if (how === "jspdf") {
    const d = new (require("jspdf").jsPDF)();
    d.addFileToVFS("D.ttf", fs.readFileSync(sans).toString("base64"));
    d.addFont("D.ttf", "D", "normal");
    d.setFont("D").setFontSize(10);
    let y = 15;
    for (const l of lines) for (const x of d.splitTextToSize(l, 180)) { d.text(x, 10, y); y += 6; }
    for (const r of rows) { r.forEach((c, i) => d.text(c, 10 + i * 50, y)); y += 6; }
    fs.writeFileSync(name, Buffer.from(d.output("arraybuffer")));
  } else if (how === "pdfmake") {
    const P = require("pdfmake/src/printer");
    const d = new P({ Roboto: { normal: sans, bold: sans } }).createPdfKitDocument({ content: [...lines, { table: { body: rows } }] });
    d.pipe(fs.createWriteStream(name));
    d.end();
  } else {
    const { PDFDocument } = require("pdf-lib");
    const d = await PDFDocument.create();
    d.registerFontkit(require("@pdf-lib/fontkit"));
    const font = await d.embedFont(fs.readFileSync(sans), { subset: true });
    const p = d.addPage([1200, 800]);
    let y = 760;
    for (const l of lines) { p.drawText(l, { x: 20, y, size: 10, font }); y -= 18; }
    for (const r of rows) { r.forEach((c, i) => p.drawText(c, { x: 20 + i * 150, y, size: 10, font })); y -= 18; }
    fs.writeFileSync(name, await d.save());
  }
})();
