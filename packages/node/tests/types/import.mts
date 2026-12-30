// Only compiled: a program of TypeScript that imports the package.
import Default, { BloodParse, LiteParse, searchItems, type ParseResult, type TextItem } from "bloodparse";

const parser: LiteParse = new BloodParse({ outputFormat: "markdown", poolSize: 2 });
const result: ParseResult = await parser.parse("document.pdf");
const found: TextItem[] = searchItems(result.pages[0].textItems, { phrase: "total" });
for await (const batch of parser.parseBatches(new Uint8Array(), { batchSize: 5 })) {
  const last: number = batch.endPage;
  console.log(last, found);
}
// @ts-expect-error an option that doesn't exist
new BloodParse({ wrong: true });
const same: BloodParse[] = [new LiteParse(), new Default()]; // each name is a class and a type
console.log(same);
