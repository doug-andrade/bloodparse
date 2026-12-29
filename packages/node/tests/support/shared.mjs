// Shared by all tests. They load the package by its own name, so through `exports` in package.json. The tests of the
// packed package run in a copy of this folder beside it, with BLOODPARSE_FIXTURES naming fixtures.
import { execFileSync } from "node:child_process";
import { once } from "node:events";
import { readFileSync, readdirSync } from "node:fs";
import { createServer } from "node:net";
import { basename, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const FIXTURES =
  process.env.BLOODPARSE_FIXTURES ?? fileURLToPath(new URL("../../../../fixtures", import.meta.url));
export const pdf = (name) => join(FIXTURES, "pdf", `${name}.pdf`);
export const expected = (folder, name) => readFileSync(join(FIXTURES, folder, name), "utf8");
export const PUNCTUATION = resolve(FIXTURES, "../packages/fixtures/typographic-punctuation.pdf");
export const QUIET = { ocrEnabled: false, quiet: true };

/** Options with which a parse of `scan` never ends: the OCR server takes the request and says nothing. */
export async function neverAnswers(t) {
  const sockets = new Set();
  const server = createServer((socket) => {
    sockets.add(socket);
    socket.on("error", () => {});
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(() => {
    for (const socket of sockets) socket.destroy();
    server.close();
  });
  const ocrServerUrl = `http://127.0.0.1:${server.address().port}`;
  return { options: { ocrServerUrl, quiet: true }, scan: pdf("receipt_scan") };
}

/** A file about a process, or undefined when that has gone, which can also happen while the file is read. */
function readProcess(file) {
  try {
    return readFileSync(file, "utf8");
  } catch (e) {
    if (e.code === "ENOENT" || e.code === "ESRCH") return undefined;
    throw e;
  }
}

/** The name and state (such as "Z" for one that has ended) of each process, by its number. macOS has no /proc. */
function processesOfMac() {
  const lines = execFileSync("/bin/ps", ["-axo", "pid=,ppid=,state=,comm="], { encoding: "utf8" }).trim().split("\n");
  return new Map(lines.map((line) => {
    const [, pid, parent, state, path] = /^\s*(\d+)\s+(\d+)\s+(\S+)\s+(.*)$/.exec(line);
    return [pid, { parent, state: state[0], name: basename(path) }];
  }));
}

/** The name and state of a process, or undefined when it has gone. */
export function stat(pid) {
  if (process.platform === "darwin") return processesOfMac().get(String(pid));
  const text = readProcess(`/proc/${pid}/stat`);
  if (text === undefined) return undefined;
  return { name: /\((.*)\)/.exec(text)[1], state: text.slice(text.lastIndexOf(")") + 2)[0] };
}

/** The process numbers of those that a process started. On Linux each of its threads has a list. */
export function childrenOf(pid) {
  if (process.platform === "darwin") {
    return [...processesOfMac()].filter(([, { parent }]) => parent === String(pid)).map(([child]) => child);
  }
  return readdirSync(`/proc/${pid}/task`).flatMap((thread) =>
    readFileSync(`/proc/${pid}/task/${thread}/children`, "utf8").split(" ").filter(Boolean));
}

/** The process numbers of the programs that this process runs. */
export function programs() {
  if (process.platform === "darwin") return childrenOf(process.pid).filter((pid) => stat(pid)?.name === "bloodparse");
  const children = readFileSync(`/proc/self/task/${process.pid}/children`, "utf8");
  return children.split(" ").filter((pid) => pid !== "" && readProcess(`/proc/${pid}/comm`) === "bloodparse\n");
}

/** Waits until no more than `count` programs are left, as one that was killed takes a moment to go, and fails after some seconds. */
export async function programsLeft(count) {
  for (let i = 0; i < 500 && programs().length > count; i++) await new Promise((done) => setTimeout(done, 10));
  if (programs().length > count) throw new Error(`still running: ${programs()}`);
}

export const noProgramLeft = () => programsLeft(0);
