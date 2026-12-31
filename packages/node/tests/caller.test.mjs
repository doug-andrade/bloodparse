// A program must not outlive the process that asked it for something, however that one ends.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:net";
import { childrenOf, pdf, stat } from "./support/shared.mjs";

/** Parses with an OCR server that never answers. Told so on stdin, it ends itself in the way that it was given. */
const CALLER = `
  import { Worker, isMainThread, workerData } from "node:worker_threads";
  const [url, scan, poolSize, how] = isMainThread ? process.argv.slice(1) : workerData;
  if (how === "terminate" && isMainThread) {
    const worker = new Worker(process.env.CALLER, { eval: true, workerData: [url, scan, poolSize, how] });
    process.stdin.once("data", () => worker.terminate());
  } else {
    if (how === "exit") process.stdin.once("data", () => process.exit(3));
    const { LiteParse } = await import(${JSON.stringify(import.meta.resolve("bloodparse"))});
    const options = { ocrServerUrl: url, quiet: true, ...(poolSize === "0" ? {} : { poolSize: Number(poolSize) }) };
    await new LiteParse(options).parse(scan);
  }`;

// one that has ended is "Z", and on Linux then "X" for a moment while it is removed
const runs = (pid) => ![undefined, "Z", "X"].includes(stat(pid)?.state);

for (const poolSize of ["0", "1"]) {
  for (const how of ["SIGKILL", "SIGTERM", "SIGINT", "exit", "terminate"]) {
    test(`${how}, ${poolSize === "0" ? "without a pool" : "with a pool"}`, async (t) => {
      const server = createServer((socket) => socket.on("error", () => {}));
      server.listen(0, "127.0.0.1");
      await once(server, "listening");
      const args = [`http://127.0.0.1:${server.address().port}`, pdf("receipt_scan"), poolSize, how];
      const caller = spawn(process.execPath, ["--input-type=module", "-e", CALLER, ...args], {
        stdio: ["pipe", "inherit", "inherit"],
        env: { ...process.env, CALLER },
      });
      t.after(() => {
        caller.kill("SIGKILL");
        server.close();
      });
      const [socket] = await once(server, "connection"); // now the program waits for the text of a page
      t.after(() => socket.destroy());
      const children = childrenOf(caller.pid);
      const program = children.find((pid) => stat(pid)?.name === "bloodparse");
      assert.ok(runs(program));
      if (how.startsWith("SIG")) caller.kill(how);
      else caller.stdin.write("now");
      for (let i = 0; i < 500 && runs(program); i++) await new Promise((done) => setTimeout(done, 10));
      assert.ok(!runs(program));
    });
  }
}
