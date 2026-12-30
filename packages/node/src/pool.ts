// Keeps some programs running. Ported from LiteParse packages/node/src/pool.ts. Not public; use
// `new BloodParse({ poolSize, parseTimeoutMs })`.

import type { EngineConfig } from "./config.js";
import { Engine, EngineStopped, type Answer, type EngineRequest } from "./engine.js";

/** A pooled parse exceeded `parseTimeoutMs` and its worker was killed.
 *
 * Only thrown in pool mode. The timed-out parse is guaranteed dead, not still
 * running in the background. `source` names the document (file path, or
 * `<N bytes>` for byte inputs).
 */
export class ParseTimeoutError extends Error {
  readonly source: string;
  readonly timeoutMs: number;

  constructor(message: string, source: string, timeoutMs: number) {
    super(message);
    this.name = "ParseTimeoutError";
    this.source = source;
    this.timeoutMs = timeoutMs;
  }
}

/** The longest that a timer of Node can wait. */
const MAX_TIMEOUT_MS = 2_147_483_647;

interface Waiter {
  resolve: (worker: Engine) => void;
  reject: (error: Error) => void;
}

const closedError = () => new Error("parser pool is closed");

/** A fixed number of programs, each killed and replaced when a parse takes too long. */
export class WorkerPool {
  private readonly idle: Engine[] = [];
  private readonly waiters: Waiter[] = [];
  private closed = false;

  constructor(
    private readonly config: EngineConfig,
    poolSize: number,
    private readonly timeoutMs?: number,
  ) {
    if (!Number.isInteger(poolSize) || poolSize < 1) {
      throw new Error("poolSize must be an integer >= 1");
    }
    if (timeoutMs !== undefined && !(timeoutMs > 0 && timeoutMs <= MAX_TIMEOUT_MS)) {
      throw new Error(`parseTimeoutMs must be finite, > 0, and <= ${MAX_TIMEOUT_MS}`);
    }
    for (let i = 0; i < poolSize; i++) this.idle.push(this.start());
  }

  private acquire(): Promise<Engine> {
    if (this.closed) return Promise.reject(closedError());
    const worker = this.idle.pop();
    if (worker?.hasStopped()) return Promise.resolve(this.start());
    if (worker !== undefined) return Promise.resolve(worker);
    return new Promise((resolve, reject) => this.waiters.push({ resolve, reject }));
  }

  private release(worker: Engine): void {
    if (this.closed) {
      worker.stop();
      return;
    }
    const waiter = this.waiters.shift();
    if (waiter !== undefined) waiter.resolve(worker);
    else this.idle.push(worker);
  }

  private start(): Engine {
    return new Engine(this.config, this.timeoutMs !== undefined);
  }

  private replace(worker: Engine): void {
    worker.kill();
    if (!this.closed) this.release(this.start());
  }

  /** Carries out one request on an idle program. `parseTimeoutMs` is for the work itself, not the wait for a program. */
  async request(request: EngineRequest, data: Uint8Array | undefined, source: string): Promise<Answer> {
    const worker = await this.acquire();
    let timer: NodeJS.Timeout | undefined;
    let expired = false;
    try {
      await worker.ready();
      if (this.timeoutMs !== undefined) {
        timer = setTimeout(() => {
          expired = true;
          worker.kill();
        }, this.timeoutMs);
      }
      const answer = await worker.request(request, data);
      this.release(worker);
      return answer;
    } catch (e) {
      if (!(e instanceof EngineStopped)) {
        this.release(worker); // it said what is wrong with the document
        throw e;
      }
      this.replace(worker);
      if (expired) {
        throw new ParseTimeoutError(
          `parse of ${source} exceeded ${this.timeoutMs}ms; the worker process was killed`,
          source,
          this.timeoutMs!,
        );
      }
      throw new Error(`bloodparse worker process died while parsing ${source}: ${e.message}`);
    } finally {
      clearTimeout(timer);
    }
  }

  /** Resolves when every program that has no work has started. */
  async warmUp(): Promise<void> {
    this.idle.forEach((worker, i) => {
      if (worker.hasStopped()) this.idle[i] = this.start();
    });
    await Promise.all(this.idle.map((worker) => worker.ready()));
  }

  /** Stops all programs, those at work once they are done. Can be repeated. */
  close(): void {
    this.closed = true;
    for (const waiter of this.waiters.splice(0)) waiter.reject(closedError());
    for (const worker of this.idle.splice(0)) worker.stop();
  }
}
