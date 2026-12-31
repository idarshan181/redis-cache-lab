// Captures every review screenshot in one run, so none can be older than the code.
// Needs the stack up (make up). It clicks real buttons, so it changes real data:
// the cache is reset and product 1 ends at price 1300.
const { chromium } = require("playwright-core");
const path = require("path");

const URL = process.env.SHOTS_URL || "http://localhost:8008/";
const OUT = path.resolve(__dirname, "../../.impeccable/review") + "/";
const CHROME = process.env.IMPECCABLE_BROWSER;
if (!CHROME) { console.error("Set IMPECCABLE_BROWSER to a Chrome/Chromium binary."); process.exit(1); }

(async () => {
  const b = await chromium.launch({ executablePath: CHROME });
  const errors = [];
  const watch = (p) => {
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    return p;
  };

  // idle, full page, both sizes
  const p = watch(await b.newPage({ viewport: { width: 1440, height: 900 } }));
  await p.goto(URL); await p.waitForTimeout(1500);
  await p.screenshot({ path: OUT + "desktop.png", fullPage: true });
  const m = watch(await b.newPage({ viewport: { width: 390, height: 844 } }));
  await m.goto(URL); await m.waitForTimeout(1500);
  await m.screenshot({ path: OUT + "mobile.png", fullPage: true });

  // click flow at 1440
  await p.click("#act-flush"); await p.waitForTimeout(900);
  await p.click("#act-read"); await p.waitForTimeout(350);
  await p.screenshot({ path: OUT + "state-miss-midflight.png" });
  await p.waitForTimeout(1200);
  await p.click("#act-read"); await p.waitForTimeout(1300);
  await p.screenshot({ path: OUT + "state-hit.png" });
  await p.click('[data-demo="stale"]'); await p.click('[data-demo="stampede"]'); await p.waitForTimeout(200);
  await p.click("#act-stale"); await p.waitForTimeout(800);
  await p.click("#act-read"); await p.waitForTimeout(1300);
  await p.screenshot({ path: OUT + "state-stale.png" });
  await p.click("#act-repair"); await p.waitForTimeout(1300);
  await p.screenshot({ path: OUT + "state-fixed.png" });
  await p.click("#herd-raw"); await p.waitForTimeout(900); await p.click("#herd-shared"); await p.waitForTimeout(1300);
  await p.screenshot({ path: OUT + "state-stampede.png", fullPage: true });
  await p.click("#act-change"); await p.waitForTimeout(300);
  await p.fill("#in-price", "-5"); await p.waitForTimeout(200);
  const saveDisabledOnNegative = await p.$eval("#editor-save", (e) => e.disabled);
  await p.fill("#in-price", "1300"); await p.selectOption("#in-product", "1");
  await p.screenshot({ path: OUT + "state-dialog.png" });
  await p.click("#editor-save"); await p.waitForTimeout(1300);

  // mobile after a hit: ticket, rider and express arc together, then the client panel
  await m.reload(); await m.waitForTimeout(1200);
  await m.click("#act-read"); await m.waitForTimeout(1300);
  await m.click("#act-read"); await m.waitForTimeout(250);
  await m.evaluate(() => window.scrollTo(0, 0));
  await m.screenshot({ path: OUT + "mobile-hit-top.png" });
  await m.waitForTimeout(1200);
  await m.locator("#col-api").scrollIntoViewIfNeeded();
  await m.screenshot({ path: OUT + "state-mobile-get.png" });

  await b.close();
  console.log(JSON.stringify({ saveDisabledOnNegative, errors }));
  if (!saveDisabledOnNegative || errors.length) process.exit(1);
})();
