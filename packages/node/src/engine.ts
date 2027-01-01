// The program `bloodparse`, asked for things over its stdin and stdout. serve.blood describes the requests and answers. It
// runs in a process of its own because PDFium can't be used from several threads, and because a crash or a parse that
// never ends then stays outside of Node.

import { spawn, spawnSync, type ChildProcessByStdio } from "node:child_process";
import type { Socket } from "node:net";
import type { Readable, Writable } from "node:stream";
import type { EngineConfig } from "./config.js";
import { programPath } from "./program.js";

const HEAD_SIZE = 16;

export interface EngineRequest {
  op: string;
  [name: string]: unknown;
}

export interface Answer {
  result: any;
  /** The files of its pictures, one after the other. */
  files: Buffer;
}

/** The program ended without an answer. */
export class EngineStopped extends Error {}

function frame(request: EngineRequest, data: Uint8Array = new Uint8Array()): Uint8Array[] {
  const text = Buffer.from(JSON.stringify(request));
  const head = Buffer.alloc(HEAD_SIZE);
  head.writeBigUInt64BE(BigInt(text.length), 0);
  head.writeBigUInt64BE(BigInt(data.length), 8);
  return [head, text, data];
}

function sizes(head: Buffer): [number, number] {
  return [Number(head.readBigUInt64BE(0)), Number(head.readBigUInt64BE(8))];
}

function toAnswer(text: Buffer, files: Buffer): Answer {
  const answer = JSON.parse(text.toString());
  if ("error" in answer) throw new Error(answer.error);
  return { result: answer.result, files };
}

/** Puts chunks together until there are as many bytes as wanted. */
class Incoming {
  private chunks: Buffer[] = [];
  private size = 0;

  push(chunk: Buffer): void {
    this.chunks.push(chunk);
    this.size += chunk.length;
  }

  take(count: number): Buffer | undefined {
    if (this.size < count) return undefined;
    const all = this.chunks.length === 1 ? this.chunks[0] : Buffer.concat(this.chunks);
    this.chunks = [all.subarray(count)];
    this.size -= count;
    return all.subarray(0, count);
  }
}

interface Waiter {
  resolve: (answer: Answer) => void;
  reject: (error: Error) => void;
}

/** One running program, which holds to `config`. */
export class Engine {
  /** Missing if it couldn't be started. */
  private readonly child: ChildProcessByStdio<Writable, Readable, null> | undefined;
  private readonly incoming = new Incoming();
  private expected: [number, number] | undefined;
  private waiters: Waiter[] = [];
  private stopped: EngineStopped | undefined;
  private readonly started: Promise<unknown>;

  /** `deadlineMs` is the time after which the caller ends a request, in place of the program's own limit on time. */
  constructor(config: EngineConfig, deadlineMs?: number) {
    // its messages go where those of Node go
    try {
      const limits = deadlineMs === undefined ? [] : ["--timeout=0", `--caller-timeout-ms=${Math.floor(deadlineMs)}`];
      const child = spawn(programPath(), ["serve", ...limits], { stdio: ["pipe", "pipe", "inherit"] });
      child.on("error", (e) => this.end(e.message));
      child.on("close", (code, signal) => this.end(`worker exited (code=${code}, signal=${signal})`));
      // without file descriptors to spare, Node gives a child without pipes, and an error later
      if (child.stdin && child.stdout) {
        this.child = child;
        // the end of the program says more than a pipe that broke
        child.stdin.on("error", () => {});
        child.stdout.on("data", (chunk: Buffer) => this.receive(chunk));
      }
    } catch (e) {
      this.end((e as Error).message);
    }
    this.started = this.request({ op: "configure", config });
    this.started.catch(() => {}); // shown to whoever waits for it
  }

  /** Resolves when the program has started, which is not part of a deadline. */
  async ready(): Promise<void> {
    await this.started;
  }

  /** Also if it could not be started, which `stopped` tells only later. */
  hasStopped(): boolean {
    return this.stopped !== undefined || this.child?.pid === undefined;
  }

  request(request: EngineRequest, data?: Uint8Array): Promise<Answer> {
    if (this.stopped !== undefined) return Promise.reject(this.stopped);
    return new Promise((resolve, reject) => {
      for (const part of frame(request, data)) this.child?.stdin.write(part);
      this.waiters.push({ resolve, reject });
      this.hold(true);
    });
  }

  private receive(chunk: Buffer): void {
    this.incoming.push(chunk);
    for (;;) {
      if (this.expected === undefined) {
        const head = this.incoming.take(HEAD_SIZE);
        if (head === undefined) return;
        this.expected = sizes(head);
      }
      const [textSize, filesSize] = this.expected;
      const body = this.incoming.take(textSize + filesSize);
      if (body === undefined) return;
      this.expected = undefined;
      const waiter = this.waiters.shift();
      if (this.waiters.length === 0) this.hold(false);
      try {
        waiter?.resolve(toAnswer(body.subarray(0, textSize), body.subarray(textSize)));
      } catch (e) {
        waiter?.reject(e as Error);
      }
    }
  }

  /** While nobody waits for an answer, the program must not keep Node from ending. */
  private hold(busy: boolean): void {
    if (this.child === undefined) return;
    const change = busy ? "ref" : "unref";
    this.child[change]();
    (this.child.stdin as Socket)[change]();
    (this.child.stdout as Socket)[change]();
  }

  private end(cause: string): void {
    this.stopped ??= new EngineStopped(cause);
    for (const waiter of this.waiters.splice(0)) waiter.reject(this.stopped);
  }

  /** Lets the program end once it has answered. */
  stop(): void {
    this.child?.stdin.end();
  }

  /** Ends the program at once. */
  kill(): void {
    this.end("worker was killed");
    this.child?.kill("SIGKILL");
    this.hold(false);
  }
}

/** Carries out one request, in a program of its own, before it returns. */
export function requestSync(config: EngineConfig, request: EngineRequest): Answer {
  const run = spawnSync(programPath(), ["serve"], {
    input: Buffer.concat([...frame({ op: "configure", config }), ...frame(request)]),
    stdio: ["pipe", "pipe", "inherit"],
    maxBuffer: Infinity,
  });
  if (run.error !== undefined) throw run.error;
  const incoming = new Incoming();
  incoming.push(run.stdout);
  let answer: Answer | undefined;
  for (let i = 0; i < 2; i++) {
    const head = incoming.take(HEAD_SIZE);
    const [textSize, filesSize] = head === undefined ? [0, 0] : sizes(head);
    const text = incoming.take(textSize);
    const files = incoming.take(filesSize);
    if (head === undefined || text === undefined || files === undefined) {
      throw new EngineStopped(`worker exited (code=${run.status}, signal=${run.signal})`);
    }
    answer = toAnswer(text, files);
  }
  return answer!;
}
