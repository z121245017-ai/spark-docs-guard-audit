import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('/Users/zhufan/Code/today-qa/web-e2e/node_modules/playwright');

const ROOT = import.meta.dirname;
const ASSETS_DIR = path.join(ROOT, 'assets');
const REF_DIR = '/Users/zhufan/.gemini/antigravity/brain/f3fb3b42-0c0b-430f-b906-8b733a569011/browser_sandbox/references';
const CHROME_PATH = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const URL = `file://${path.join(ROOT, 'replay.html')}`;

function assert(cond, msg) {
  if (!cond) throw new Error(`ASSERTION FAILED: ${msg}`);
}

async function main() {
  fs.mkdirSync(ASSETS_DIR, { recursive: true });
  fs.mkdirSync(REF_DIR, { recursive: true });

  const browser = await chromium.launch({
    executablePath: fs.existsSync(CHROME_PATH) ? CHROME_PATH : undefined,
    headless: true,
    args: ['--no-sandbox']
  });

  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 1080 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    const errs = [];
    page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
    page.on('pageerror', (e) => errs.push(String(e)));

    await page.goto(URL, { waitUntil: 'load' });
    await page.waitForTimeout(200);

    const caseCount = await page.locator('.case-btn').count();
    assert(caseCount === 8, `Expected 8 cases, got ${caseCount}`);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
    assert(!overflow, 'Horizontal overflow on replay.html');
    assert(errs.length === 0, `Errors: ${errs.join('; ')}`);

    // Screenshot 1: Overview (case_01_cli_flag_drift selected)
    const p1 = path.join(ASSETS_DIR, 'overview.png');
    await page.screenshot({ path: p1 });
    fs.copyFileSync(p1, path.join(REF_DIR, 'spark-docs-guard-overview.png'));

    // Click case_06 disagreement to capture honest FP analysis
    await page.locator('.case-btn[data-id="case_06_clean_cli_packager"]').click();
    await page.waitForTimeout(150);
    const p2 = path.join(ASSETS_DIR, 'disagreement_case06.png');
    await page.screenshot({ path: p2 });
    fs.copyFileSync(p2, path.join(REF_DIR, 'spark-docs-guard-case06.png'));

    await ctx.close();
    console.log('WALKTHROUGH_PASS: replay.html verified (8 cases, 0 errors, 2 screenshots written).');
  } finally {
    await browser.close();
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
