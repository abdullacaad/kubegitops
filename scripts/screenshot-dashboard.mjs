#!/usr/bin/env node
// Screenshot the Streamlit dashboard after it actually renders.
// Chrome's --virtual-time-budget fires before Streamlit's websocket
// round-trip finishes (skeleton screen), so drive Chrome over CDP and
// poll the DOM for the rendered banner before capturing.
// Usage: node scripts/screenshot-dashboard.mjs <url> <output.png> [chrome-binary]
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const [url, output, chromeBin = "google-chrome"] = process.argv.slice(2);
if (!url || !output) {
  console.error("usage: screenshot-dashboard.mjs <url> <output.png> [chrome]");
  process.exit(2);
}
const PORT = 9222;
const chrome = spawn(chromeBin, [
  "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
  "--window-size=1600,1100", `--remote-debugging-port=${PORT}`,
  "--remote-allow-origins=*", "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitJson(path, options) {
  for (let i = 0; i < 60; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}${path}`, options);
      if (res.ok) return await res.json();
    } catch { /* chrome not up yet */ }
    await sleep(500);
  }
  throw new Error(`Chrome DevTools endpoint ${path} never came up`);
}

try {
  await waitJson("/json/version");
  const target = await waitJson(`/json/new?${encodeURIComponent(url)}`, { method: "PUT" });
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  let id = 0;
  const pending = new Map();
  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) {
      pending.get(msg.id)(msg);
      pending.delete(msg.id);
    }
  };
  const send = (method, params = {}) => new Promise((resolve) => {
    const msgId = ++id;
    pending.set(msgId, resolve);
    ws.send(JSON.stringify({ id: msgId, method, params }));
  });
  await send("Page.enable");
  await send("Runtime.enable");
  // Poll until Streamlit renders the console + data-mode banner.
  let rendered = false;
  for (let i = 0; i < 120 && !rendered; i++) {
    const reply = await send("Runtime.evaluate", {
      expression: `document.body && document.body.innerText.includes("KubeGitOps console")
        && (document.body.innerText.includes("LIVE CLUSTER DATA")
            || document.body.innerText.includes("SIMULATED DATA"))`,
      returnByValue: true,
    });
    rendered = reply.result?.result?.value === true;
    if (!rendered) await sleep(500);
  }
  if (!rendered) throw new Error("dashboard did not render within 60s");
  await sleep(1000); // let cards/tables paint
  const shot = await send("Page.captureScreenshot", { format: "png" });
  const data = shot.result?.data;
  if (!data) throw new Error("captureScreenshot returned no data");
  writeFileSync(output, Buffer.from(data, "base64"));
  console.log(`screenshot written: ${output}`);
  ws.close();
} finally {
  chrome.kill();
}
