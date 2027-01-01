// node scripts/resin/shoot.cjs <url-path-with-query> <out.png> [width]
const { chromium } = require("playwright");
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "..", "..");
(async () => {
const types = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".stl": "model/stl" };
const server = http.createServer((req, res) => {
  const p = path.join(root, decodeURIComponent(req.url.split("?")[0]));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" });
  fs.createReadStream(p).pipe(res);
}).listen(0, "127.0.0.1");
await new Promise(r => server.once("listening", r));
const port = server.address().port;
const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const page = await browser.newPage({ viewport: { width: +(process.argv[4] || 1640), height: 900 }, deviceScaleFactor: 1 });
page.on("console", m => { if (m.type() === "error") console.error(m.text()); });
await page.goto(`http://127.0.0.1:${port}${process.argv[2]}`);
await page.waitForSelector("body[data-done='1']", { timeout: 600000 });
await page.screenshot({ path: process.argv[3], fullPage: true });
await browser.close(); server.close();
console.log("wrote", process.argv[3]);

})().catch((e) => { console.error(e); process.exit(1); });
