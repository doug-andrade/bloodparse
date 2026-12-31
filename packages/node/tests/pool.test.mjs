// Pool mode. Ported from LiteParse packages/node/tests/pool.test.mjs. A parse that is too slow is one whose OCR server
// never answers. LiteParse's tests of how Node itself was started have no counterpart: the workers aren't Node.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import { readFileSync, statSync } from "node:fs";
import { LiteParse, ParseTimeoutError } from "bloodparse";
import { neverAnswers, noProgramLeft, pdf, programs, programsLeft, QUIET } from "./support/shared.mjs";

const SAMPLE = pdf("sample");

/** A pool that is closed after the test. */
function pool(t, options) {
  const parser = new LiteParse({ ...QUIET, ...options });
  t.after(async () => {
    parser.close();
    await noProgramLeft();
  });
  return parser;
}

test("a pool gives what a program of its own gives", async (t) => {
  const expected = await new LiteParse(QUIET).parse(SAMPLE);
  const pooled = pool(t, { poolSize: 2 });
  assert.deepEqual(await pooled.parse(SAMPLE), expected);
  assert.deepEqual(await pooled.parse(readFileSync(SAMPLE)), expected);
});

test("wrong pool options are refused", () => {
  assert.throws(() => new LiteParse({ parseTimeoutMs: 5000 }), /parseTimeoutMs requires poolSize/);
  for (const poolSize of [0, 1.5, NaN]) assert.throws(() => new LiteParse({ poolSize }), /poolSize must be an integer >= 1/);
  for (const parseTimeoutMs of [0, NaN, Infinity, 2_147_483_648, Number.MAX_VALUE]) {
    assert.throws(() => new LiteParse({ poolSize: 1, parseTimeoutMs }), /parseTimeoutMs must be finite/);
  }
  assert.deepEqual(programs(), []);
});

test("the longest deadline of a timer is accepted", async (t) => {
  const pooled = pool(t, { poolSize: 1, parseTimeoutMs: 2_147_483_647 });
  assert.equal((await pooled.parse(SAMPLE)).pages.length, 1);
});

for (const asBytes of [true, false]) {
  test(`a timeout kills the worker and names the ${asBytes ? "size" : "file"}`, async (t) => {
    const { options, scan } = await neverAnswers(t);
    const pooled = pool(t, { ...options, ocrEnabled: true, poolSize: 1, parseTimeoutMs: 1000 });
    await pooled.warmUp();
    const before = programs();
    await assert.rejects(pooled.parse(asBytes ? readFileSync(scan) : scan), (e) => {
      assert.ok(e instanceof ParseTimeoutError);
      assert.equal(e.name, "ParseTimeoutError");
      assert.equal(e.timeoutMs, 1000);
      assert.equal(e.source, asBytes ? `<${statSync(scan).size} bytes>` : scan);
      return true;
    });
    // the replacement serves what comes after
    assert.ok((await pooled.parse(SAMPLE)).text.length > 0);
    await programsLeft(1);
    assert.equal(programs().length, 1);
    assert.notDeepEqual(programs(), before);
  });
}

test("a worker outlives a parse that fails", async (t) => {
  const pooled = pool(t, { poolSize: 1 });
  await pooled.warmUp();
  const before = programs();
  await assert.rejects(pooled.parse(Buffer.from("%PDF-1.4 not actually a pdf")), (e) => !(e instanceof ParseTimeoutError));
  assert.ok((await pooled.parse(SAMPLE)).text.length > 0);
  assert.deepEqual(programs(), before);
});

test("a worker that dies is replaced", async (t) => {
  const { options, scan } = await neverAnswers(t);
  const pooled = pool(t, { ...options, ocrEnabled: true, poolSize: 1 });
  await pooled.warmUp();
  const parse = pooled.parse(scan);
  setTimeout(() => process.kill(Number(programs()[0]), "SIGKILL"), 100);
  await assert.rejects(parse, /worker process died while parsing .*receipt_scan\.pdf: worker exited \(code=null, signal=SIGKILL\)/);
  assert.ok((await pooled.parse(SAMPLE)).text.length > 0);
});

test("a worker that dies without work is replaced unnoticed", async (t) => {
  const pooled = pool(t, { poolSize: 1 });
  await pooled.warmUp();
  process.kill(Number(programs()[0]), "SIGKILL");
  await noProgramLeft();
  await new Promise((done) => setTimeout(done, 100));
  assert.ok((await pooled.parse(SAMPLE)).text.length > 0);
});

/** Uses up all file descriptors while a parse hangs, tries more parses, and closes them again. */
const WITHOUT_DESCRIPTORS = `
  import assert from "node:assert/strict";
  import { closeSync, openSync } from "node:fs";
  import { LiteParse, ParseTimeoutError } from ${JSON.stringify(import.meta.resolve("bloodparse"))};
  const [options, scan, sample] = JSON.parse(process.argv[1]);
  const pooled = new LiteParse(options);
  await pooled.warmUp();
  const parse = pooled.parse(scan);
  await new Promise((done) => setTimeout(done, 300));
  const held = [];
  assert.throws(() => {
    for (;;) held.push(openSync("/dev/null", "r"));
  }, /EMFILE/);
  const tries = await Promise.allSettled([parse, pooled.parse(sample), pooled.parse(sample)]);
  for (const file of held) closeSync(file);
  assert.ok(tries[0].reason instanceof ParseTimeoutError);
  for (const { reason } of tries.slice(1)) assert.match(reason.message, /EMFILE/);
  assert.ok((await pooled.parse(sample)).text.length > 0);
  await pooled.close();`;

test("the program's own limits are errors of the document", async (t) => {
  const { options, scan } = await neverAnswers(t);
  process.env.BLOODPARSE_TIMEOUT = "1";
  t.after(() => delete process.env.BLOODPARSE_TIMEOUT);
  const pooled = pool(t, { ...options, ocrEnabled: true, poolSize: 1 });
  await pooled.warmUp();
  // not after the limit: the program starts itself again in its place then, and has another name for a moment
  const before = programs();
  assert.equal(before.length, 1);
  await assert.rejects(pooled.parse(scan), /takes longer than 1 s/);
  assert.ok((await pooled.parse(SAMPLE)).text.length > 0);
  assert.deepEqual(programs(), before);
});

test("a deadline of the caller holds in place of the program's own", async (t) => {
  const { options, scan } = await neverAnswers(t);
  process.env.BLOODPARSE_TIMEOUT = "1";
  t.after(() => delete process.env.BLOODPARSE_TIMEOUT);
  const pooled = pool(t, { ...options, ocrEnabled: true, poolSize: 1, parseTimeoutMs: 2000 });
  await assert.rejects(pooled.parse(scan), ParseTimeoutError);
});

test("a worker that can't start leaves its place to the next", async (t) => {
  const { options, scan } = await neverAnswers(t);
  const all = { ...options, ocrEnabled: true, quiet: true, poolSize: 1, parseTimeoutMs: 1000 };
  const args = ["--input-type=module", "-e", WITHOUT_DESCRIPTORS, JSON.stringify([all, scan, SAMPLE])];
  const child = spawn("sh", ["-c", 'ulimit -n 256; exec "$0" "$@"', process.execPath, ...args], {
    stdio: ["ignore", "inherit", "inherit"],
    timeout: 30_000,
  });
  const [code] = await once(child, "exit");
  assert.equal(code, 0);
});

test("close() ends the pool, also for those who wait", async () => {
  const pooled = new LiteParse({ ...QUIET, poolSize: 1 });
  const parses = Promise.allSettled([pooled.parse(SAMPLE), pooled.parse(SAMPLE)]);
  await new Promise((done) => setImmediate(done));
  pooled.close();
  const [first, second] = await parses;
  assert.ok(first.value.text.length > 0);
  assert.match(second.reason.message, /parser pool is closed/);
  await assert.rejects(pooled.parse(SAMPLE), /parser pool is closed/);
  pooled.close();
  await noProgramLeft();
});

test("pooled parses run at the same time", async (t) => {
  const pooled = pool(t, { poolSize: 4 });
  await pooled.warmUp();
  const names = ["sample", "outline", "page_labels", "filled_acroform"];
  const alone = await Promise.all(names.map((name) => new LiteParse(QUIET).parse(pdf(name))));
  const results = await Promise.all([...names, ...names].map((name) => pooled.parse(pdf(name))));
  assert.deepEqual(results, [...alone, ...alone]);
  assert.equal(programs().length, 4);
});

test("a pool that isn't closed doesn't keep Node from ending", () => {
  const script = `
    import { LiteParse } from ${JSON.stringify(import.meta.resolve("bloodparse"))};
    const parser = new LiteParse(${JSON.stringify({ ...QUIET, poolSize: 2 })});
    console.log((await parser.parse(${JSON.stringify(SAMPLE)})).pages.length);`;
  const run = spawnSync(process.execPath, ["--input-type=module", "-e", script], { encoding: "utf8", timeout: 20_000 });
  assert.equal(run.error, undefined);
  assert.deepEqual([run.status, run.stdout], [0, "1\n"], run.stderr);
});
