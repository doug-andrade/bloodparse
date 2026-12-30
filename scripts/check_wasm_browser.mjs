#!/usr/bin/env node
/* Runs packages/wasm in a browser, on the page and in a worker, and compares what it gives with what Node gives.

Usage: node scripts/check_wasm_browser.mjs [BROWSER]. BROWSER is a program of the Chrome family; without one, the first
found. */
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const PDFS = ["pdf/sample.pdf", "pdf/filled_acroform.pdf", "complexity/ocr_signals_1.pdf"];
const TYPES = { ".js": "text/javascript", ".wasm": "application/wasm", ".pdf": "application/pdf" };

/* Runs in the page, in a worker and in Node, so it can use nothing from outside. */
async function check(package_, read, names) {
  await package_.default();
  const out = {};
  for (const name of names) {
    const asked = [];
    const parser = new package_.BloodParse({
      outputFormat: "markdown", extractScreenshots: true, extractFormFields: true, includeComplexity: true, ocrEnabled: true,
      numWorkers: 2,
      ocrEngine: {
        async recognize(png, width, height) {
          asked.push([png.length, width, height]);
          return [{ text: "Read by an engine", bbox: [10, 10, 300, 40], confidence: 0.9 }];
        },
      },
    });
    const bytes = await read(name);
    const result = await parser.parse(bytes);
    for (const shot of result.screenshots) {
      const hash = await crypto.subtle.digest("SHA-256", shot.imageBytes);
      shot.imageBytes = Array.from(new Uint8Array(hash)).join();
    }
    out[name] = { asked, result, complexity: await parser.isComplex(bytes) };
  }
  return JSON.stringify(out);
}

const inBrowser = `
import * as package_ from "/packages/wasm/index.js";
const check = ${check};
const read = async (name) => new Uint8Array(await (await fetch("/fixtures/" + name)).arrayBuffer());
const run = () => check(package_, read, ${JSON.stringify(PDFS)}).catch((e) => String(e.stack ?? e));
`;
const FILES = {
  "/": `<!doctype html><title>bloodparse</title><script type="module" src="/page.js"></script>`,
  "/worker.js": `${inBrowser} postMessage(await run());`,
  "/page.js": `${inBrowser}
    const page = await run();
    const worker = new Worker("/worker.js", { type: "module" });
    worker.onerror = (e) => fetch("/done", { method: "POST", body: JSON.stringify([page, e.message]) });
    worker.onmessage = (e) => fetch("/done", { method: "POST", body: JSON.stringify([page, e.data]) });`,
};

const browser = process.argv[2] ?? [
  "/opt/pw-browsers/chromium", "/usr/bin/google-chrome", "/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
].find((path) => existsSync(path));
if (!browser) throw new Error("no browser found: give the path of one");

let finish;
const answer = new Promise((done) => (finish = done));
const server = createServer((request, response) => {
  if (request.url === "/done") {
    const parts = [];
    request.on("data", (part) => parts.push(part)).on("end", () => finish(JSON.parse(Buffer.concat(parts))));
    response.end();
    return;
  }
  try {
    const path = new URL(request.url, "http://localhost").pathname;
    const body = FILES[path] ?? readFileSync(join(ROOT, path));
    response.setHeader("Content-Type", path === "/" ? "text/html" : (TYPES[extname(path)] ?? "application/octet-stream"));
    response.end(body);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));

const profile = mkdtempSync(join(tmpdir(), "bloodparse-browser-"));
const url = `http://127.0.0.1:${server.address().port}/`;
const program = spawn(browser, ["--headless", "--no-sandbox", "--no-proxy-server", `--user-data-dir=${profile}`, url], { stdio: "ignore", detached: true });
const slow = setTimeout(() => finish(["no answer in 60 seconds", ""]), 60000);
const [page, worker] = await answer;
clearTimeout(slow);
// with the processes it started, which still write to the profile
try { process.kill(-program.pid, "SIGKILL"); } catch {}
await new Promise((done) => (program.exitCode === null && program.signalCode === null ? program.once("exit", done) : done()));
server.close();
rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });

const want = await check(await import("../packages/wasm/index.js"), (name) => new Uint8Array(readFileSync(join(ROOT, "fixtures", name))), PDFS);
for (const [where, got] of [["the page", page], ["a worker", worker]]) {
  const ok = got === want;
  console.log(`${ok ? "ok" : "DIFFERENT"} in ${where}${ok ? "" : `: ${got.slice(0, 500)}`}`);
  if (!ok) process.exitCode = 1;
}
