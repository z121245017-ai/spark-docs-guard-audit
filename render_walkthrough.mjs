import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';

const ROOT = import.meta.dirname;
const ASSETS_DIR = path.join(ROOT, 'assets');
const URL = `file://${encodeURI(path.join(ROOT, 'replay.html'))}`;

const CANDIDATE_BROWSERS = [
  process.env.CHROME_PATH,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser'
].filter(Boolean);

function findBrowser() {
  for (const p of CANDIDATE_BROWSERS) {
    if (fs.existsSync(p)) return p;
  }
  throw new Error('No Chrome/Chromium binary found. Set CHROME_PATH env var.');
}

function assert(cond, msg) {
  if (!cond) throw new Error(`ASSERTION FAILED: ${msg}`);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  fs.mkdirSync(ASSETS_DIR, { recursive: true });
  const chromeBin = findBrowser();
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'spark-replay-cdp-'));
  const port = 9510 + Math.floor(Math.random() * 350);

  const chrome = spawn(
    chromeBin,
    [
      '--headless=new',
      '--disable-gpu',
      '--no-first-run',
      '--no-default-browser-check',
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${userDataDir}`,
      'about:blank'
    ],
    { stdio: 'ignore' }
  );

  try {
    let targets = null;
    for (let i = 0; i < 40; i += 1) {
      try {
        const res = await fetch(`http://127.0.0.1:${port}/json/list`);
        if (res.ok) {
          targets = await res.json();
          if (targets.length > 0) break;
        }
      } catch {}
      await sleep(150);
    }
    assert(targets && targets.length > 0, 'Chrome CDP failed to expose a page target');

    const pageTarget = targets.find((t) => t.type === 'page') || targets[0];
    const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      ws.addEventListener('open', resolve);
      ws.addEventListener('error', reject);
    });

    let msgId = 0;
    const pending = new Map();
    const events = [];
    ws.addEventListener('message', (ev) => {
      const data = JSON.parse(ev.data);
      if (data.id && pending.has(data.id)) {
        const { resolve, reject } = pending.get(data.id);
        pending.delete(data.id);
        if (data.error) reject(new Error(data.error.message));
        else resolve(data.result);
      } else if (data.method) {
        events.push(data);
      }
    });

    const send = (method, params = {}) =>
      new Promise((resolve, reject) => {
        const id = ++msgId;
        pending.set(id, { resolve, reject });
        ws.send(JSON.stringify({ id, method, params }));
      });

    await send('Page.enable');
    await send('Runtime.enable');
    await send('Network.enable');
    await send('Emulation.setDeviceMetricsOverride', {
      width: 1440,
      height: 1080,
      deviceScaleFactor: 1,
      mobile: false
    });

    await send('Page.navigate', { url: URL });
    await sleep(600);

    const checkRes = await send('Runtime.evaluate', {
      expression: `JSON.stringify({
        caseCount: document.querySelectorAll('.case-btn').length,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 2
      })`,
      returnByValue: true
    });
    const check = JSON.parse(checkRes.result.value);
    assert(check.caseCount === 8, `Expected 8 cases, got ${check.caseCount}`);
    assert(!check.overflow, 'Horizontal overflow on replay.html');

    const exceptions = events.filter((e) => e.method === 'Runtime.exceptionThrown');
    const consoleErrors = events.filter(
      (e) => e.method === 'Runtime.consoleAPICalled' && e.params.type === 'error'
    );
    assert(exceptions.length === 0 && consoleErrors.length === 0, 'Console or runtime error on replay.html');

    // Screenshot 1: Overview (case_01_cli_flag_drift selected)
    const shot1 = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(path.join(ASSETS_DIR, 'overview.png'), Buffer.from(shot1.data, 'base64'));

    // Click case_06 disagreement to capture honest FP analysis
    await send('Runtime.evaluate', {
      expression: `(() => {
        const btn = document.querySelector('.case-btn[data-id="case_06_clean_cli_packager"]');
        if (!btn) throw new Error('case_06 button not found');
        btn.click();
      })()`,
      returnByValue: true
    });
    await sleep(250);

    const shot2 = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(path.join(ASSETS_DIR, 'disagreement_case06.png'), Buffer.from(shot2.data, 'base64'));

    ws.close();
    console.log('WALKTHROUGH_PASS: replay.html verified via standalone CDP (8 cases, 0 errors, 2 screenshots written).');
  } finally {
    chrome.kill('SIGTERM');
    await sleep(300);
    fs.rmSync(userDataDir, { recursive: true, force: true });
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
