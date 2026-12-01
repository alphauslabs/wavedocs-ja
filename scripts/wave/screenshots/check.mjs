// Check that the images used by the Wave articles match shots.json (run in CI by check-wave).
//   - An article references an image not defined in shots.json -> fail (it cannot be retaken)
//   - shots.json defines an image no article references        -> fail (dead definition)
//   - A referenced image file does not exist                    -> fail
//   - The alt text differs between the article and shots.json   -> warning only
// Needs only Node (no packages), so CI does not install anything.
import { readFile, stat } from "node:fs/promises";
import { resolve, dirname, normalize, relative } from "node:path";

const here = new URL(".", import.meta.url).pathname;
const repoRoot = resolve(here, "../../..");
const docsRoot = resolve(repoRoot, "docs/wave");
const config = JSON.parse(await readFile(resolve(here, "shots.json"), "utf8"));
const defined = new Map(config.shots.map((s) => [normalize(s.file), s]));

// Only published Wave pages: the `- "wave/..."` list items in the nav of mkdocs.yml
// (redirect_maps entries also look like "wave/....md" but are `key: value` lines, not list items)
async function publishedPages() {
  const mkdocs = await readFile(resolve(repoRoot, "mkdocs.yml"), "utf8");
  return [...mkdocs.matchAll(/^\s*-\s*"(wave\/[^"]+\.md)"\s*$/gm)].map((m) => resolve(repoRoot, "docs", m[1]));
}

const IMG = /!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g;
const referenced = new Map(); // file (relative to docs/wave) -> [{ md, alt }]
for (const md of await publishedPages()) {
  const text = await readFile(md, "utf8");
  for (const m of text.matchAll(IMG)) {
    if (/^https?:/.test(m[2])) continue;
    const file = relative(docsRoot, normalize(resolve(dirname(md), m[2])));
    if (!referenced.has(file)) referenced.set(file, []);
    referenced.get(file).push({ md: relative(repoRoot, md), alt: m[1] });
  }
}

let problems = 0;
for (const [file, uses] of referenced) {
  if (!defined.has(file)) {
    console.error(`✗ shots.json に無い画像を参照: docs/wave/${file}  （${uses.map((u) => u.md).join(", ")}）`);
    problems++;
  }
  try {
    await stat(resolve(docsRoot, file));
  } catch {
    console.error(`✗ 画像ファイルが無い: docs/wave/${file}  （${uses.map((u) => u.md).join(", ")}）`);
    problems++;
  }
  const def = defined.get(file);
  for (const u of uses) {
    if (def && def.alt && u.alt !== def.alt) {
      console.warn(`⚠ alt が shots.json と違う: docs/wave/${file} in ${u.md}\n    記事: ${u.alt}\n    定義: ${def.alt}`);
    }
  }
}
for (const file of defined.keys()) {
  if (!referenced.has(file)) {
    console.error(`✗ shots.json にあるが記事から参照されていない: docs/wave/${file}`);
    problems++;
  }
}
console.log(problems ? `${problems} 件` : `✅ 画像 ${referenced.size} 枚、すべて shots.json と対応`);
process.exit(problems ? 1 : 0);
