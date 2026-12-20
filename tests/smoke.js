// Browser smoke test: opens every view of the web app and fails on any JavaScript error.
//   node tests/smoke.js        (needs the playwright package and Chromium)
const path = require("path");
const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && !/fonts\.(googleapis|gstatic)/.test(m.text()) && errors.push(m.text()));
  const url = "file://" + path.resolve(__dirname, "../app/index.html");
  const check = async (hash, selector, expect) => {
    await page.goto(url + hash);
    await page.waitForTimeout(250);
    const text = await page.innerText(selector);
    if (!text.includes(expect)) throw new Error(`${hash}: expected "${expect}" in ${selector}`);
    console.log("ok", hash || "#overview");
  };
  try {
    await check("", "#first", "1");
    await check("#pipeline", "#count", "Showing");
    await page.selectOption("#sort", "now");
    const first = await page.getAttribute("#list .row", "data-s");
    await check(`#account-${first}`, "#drawer", "Priority now");
    await check(`#account-${first}`, "#drawer", "Data confidence");
    await check("#report", "#paper", "Signal freshness");
    await check("#results", "#res-note", "Dry run");
    await page.click("#sim");
    const sim = await page.innerText("#res-note");
    if (!sim.includes("Simulated")) throw new Error("simulated outcomes did not load");
    console.log("ok #results (simulated)");
    await check("#method", "#gloss", "Hiring fast");
    if (errors.length) throw new Error("Page errors:\n" + errors.join("\n"));
    console.log("Smoke test passed");
  } catch (e) {
    console.error(e.message);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
