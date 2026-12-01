// Take the screenshots defined in shots.json and write them under docs/wave/.
//   pnpm shots                       # all
//   pnpm shots dashboard-overview    # only files whose name contains the filter
// Prerequisite: the targets in shots.json must be running. Start the wave-apps standalone
// harness on a separate port, e.g. `DASHBOARD_DEV_PORT=4620 pnpm dev` (the default ports
// belong to people's own dev servers).
import { chromium } from "playwright";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";

const here = new URL(".", import.meta.url).pathname;
const docsRoot = resolve(here, "../../../docs/wave");
const config = JSON.parse(await readFile(resolve(here, "shots.json"), "utf8"));
const filter = process.argv[2] ?? "";

function baseUrl(name) {
  const t = config.targets[name];
  if (!t) throw new Error(`shots.json の targets に無い: ${name}`);
  return process.env[t.env] ?? t.default;
}

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: config.viewport,
  deviceScaleFactor: config.deviceScaleFactor ?? 1,
  locale: "ja-JP",
  timezoneId: "Asia/Tokyo",
  reducedMotion: "reduce",
});

let failed = 0;
for (const shot of config.shots) {
  if (filter && !shot.file.includes(filter)) continue;
  const url = baseUrl(shot.target) + shot.path;
  const page = await context.newPage();
  try {
    // Tall screens must get a taller viewport, or the off-screen part renders blank
    if (shot.viewport) await page.setViewportSize({ ...config.viewport, ...shot.viewport });
    await page.goto(url, { waitUntil: "networkidle" });
    if (shot.waitFor) await page.locator(shot.waitFor).first().waitFor({ state: "visible" });
    for (const step of shot.steps ?? []) {
      if (step.click) await page.locator(step.click).first().click();
      if (step.fill) await page.locator(step.fill.selector).first().fill(step.fill.value);
      if (step.waitFor) await page.locator(step.waitFor).first().waitFor({ state: "visible" });
    }
    // Wait for fonts and charts (networkidle fires before echarts finishes its first render)
    await page.waitForTimeout(shot.settleMs ?? 500);
    const mask = (shot.mask ?? []).map((s) => page.locator(s));
    const maskColor = shot.maskColor ?? config.maskColor ?? "#e5e7eb";
    const out = resolve(docsRoot, shot.file);
    if (shot.clip) {
      // Crop several elements together (when no single element wraps them): bounding box + padding
      const boxes = [];
      for (const sel of shot.clip) boxes.push(await page.locator(sel).first().boundingBox());
      const pad = shot.pad ?? 8;
      const x = Math.min(...boxes.map((b) => b.x)) - pad;
      const y = Math.min(...boxes.map((b) => b.y)) - pad;
      const r = Math.max(...boxes.map((b) => b.x + b.width)) + pad;
      const btm = Math.max(...boxes.map((b) => b.y + b.height)) + pad;
      await page.screenshot({ path: out, mask, maskColor, animations: "disabled", clip: { x, y, width: r - x, height: btm - y } });
    } else if (shot.selector) {
      const el = page.locator(shot.selector).first();
      // An element taller than the viewport renders blank off-screen, so stretch the viewport to fit it
      const box = await el.boundingBox();
      const need = Math.ceil(box.y + box.height + 24);
      const vp = page.viewportSize();
      if (need > vp.height) {
        await page.setViewportSize({ width: vp.width, height: need });
        await page.waitForTimeout(shot.settleMs ?? 500);
      }
      await el.screenshot({ path: out, mask, maskColor, animations: "disabled" });
    } else {
      await page.screenshot({ path: out, mask, maskColor, animations: "disabled", fullPage: shot.fullPage ?? false });
    }
    console.log(`✓ ${shot.file}  ← ${url}`);
  } catch (e) {
    failed++;
    console.error(`✗ ${shot.file}  ← ${url}\n  ${e.message.split("\n")[0]}`);
  } finally {
    await page.close();
  }
}
await browser.close();
process.exit(failed ? 1 : 0);
