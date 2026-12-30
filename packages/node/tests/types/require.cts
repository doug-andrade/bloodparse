// Only compiled: the same with `require`.
import { BloodParse, ParseTimeoutError } from "bloodparse";

new BloodParse({ poolSize: 1, parseTimeoutMs: 5 }).parse("document.pdf").catch((e: unknown) => {
  if (e instanceof ParseTimeoutError) console.log(e.source, e.timeoutMs);
});
