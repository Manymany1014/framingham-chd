// 在無頭 Edge 中逐一操作最終報告，核對數字與程式碼連結。
// 執行方式（專案根目錄）：node src/check_final.mjs outputs/最終報告_v1.html
// 也可以給 http(s) 網址，直接測試線上的報告
import { spawn, execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve, basename } from "node:path";
import { pathToFileURL } from "node:url";

const online = /^https?:/.test(process.argv[2]);
const report = online ? process.argv[2] : resolve(process.argv[2]), tag = online ? "線上報告" : basename(report, ".html");
const html = online ? await (await fetch(report)).text() : readFileSync(report, "utf8");
const D = JSON.parse(html.match(/<script type="application\/json" id="payload">([\s\S]*?)<\/script>/)[1]);
let failed = 0;
const check = (name, ok, detail = "") => { if (!ok) failed++; console.log(`${ok ? "通過" : "失敗"}｜${name}${detail ? "｜" + detail : ""}`); };
const git = (...a) => execFileSync("git", a, { encoding: "utf8" });

// 程式碼連結：在本機 git 的同一 commit 中，檔案與行號內容必須吻合
const links = Object.values(D.figures).flat();
const badLinks = links.filter(c => {
  const lines = git("show", `${D.sha}:${c.path}`).split(/\r?\n/);
  return !(lines[c.a - 1].includes(c.start) && lines.slice(c.a - 1, c.b).join("\n") === c.snippet && c.url.includes(D.sha) && c.url.endsWith(`#L${c.a}-L${c.b}`));
});
check("程式碼連結的檔案與行號和該 commit 內容吻合", !badLinks.length, `${links.length} 個連結`);
check("各輪 model.py 連結指向的 commit 存在", D.rounds.every(r => git("cat-file", "-t", r.url.split("/blob/")[1].split("/")[0]).trim() === "commit"), `${D.rounds.length} 個`);

// 數字：直接對照前三題的輸出檔
const tsv = readFileSync("autoresearch/loop-261231-q3/results.tsv", "utf8").trim().split(/\r?\n/).slice(2).map(l => l.split("\t"));
const test = JSON.parse(readFileSync("q3/test_result.json", "utf8"));
check("各輪 AUC 與 results.tsv 一致", tsv.length === D.rounds.length && tsv.every((r, i) => +r[3] === D.rounds[i].auc), `${tsv.length} 輪`);
check("test 結果與 test_result.json 一致", JSON.stringify(test) === JSON.stringify(D.test));

const profile = mkdtempSync(join(tmpdir(), "fhs-edge-"));
const proc = spawn("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
try {
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 100 && !existsSync(portFile); i++) await sleep(100);
  const port = readFileSync(portFile, "utf8").split("\n")[0];
  const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
  let id = 0; const waiting = new Map(), errors = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id) { waiting.get(m.id)(m); waiting.delete(m.id); }
    if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.text);
  };
  const send = (method, params = {}) => new Promise(r => { waiting.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  const js = async expr => (await send("Runtime.evaluate", { expression: expr, returnByValue: true })).result.result.value;
  const mouse = (type, x, y) => send("Input.dispatchMouseEvent", { type, x, y, button: type === "mouseMoved" ? "none" : "left", clickCount: 1 });
  const center = async (sel, fx = .5) => JSON.parse(await js(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});e.scrollIntoView({block:"center"});const r=e.getBoundingClientRect();return JSON.stringify([r.x+r.width*${fx},r.y+r.height/2])})()`));
  const click = async sel => { const [x, y] = await center(sel); await mouse("mouseMoved", x, y); await mouse("mousePressed", x, y); await mouse("mouseReleased", x, y); await sleep(120); };
  const hover = async (sel, fx) => { const [x, y] = await center(sel, fx); await mouse("mouseMoved", x, y); await sleep(120); return js(`(()=>{const t=document.querySelector("#tip");return t.style.display==="block"?t.textContent.replace(/\\n/g," "):""})()`); };
  const shot = async name => writeFileSync(join("outputs/screenshots", `${tag}_${name}.png`), Buffer.from((await send("Page.captureScreenshot")).result.data, "base64"));

  await send("Runtime.enable"); await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1100, height: 1000, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: online ? report : pathToFileURL(report).href });
  await sleep(1500);

  const visible = () => js(`[...document.querySelectorAll("section")].filter(s=>!s.hidden).map(s=>s.id).join()`);
  for (const s of ["s2", "s3", "s4", "s1"]) {
    await click(`#tabs button[data-s="${s}"]`);
    check(`章節按鈕 ${s}`, await visible() === s);
    await js("scrollTo(0,0)"); await shot(s);
  }
  await click('#tabs button[data-s="all"]');
  check("章節按鈕「全部」", await visible() === "s1,s2,s3,s4");
  const incomplete = await js(`[...document.querySelectorAll("figure")].filter(f=>{const t=f.querySelector("figcaption")?.textContent||"";return !(t.includes("產生程式")&&t.includes("怎麼看")&&t.includes("結論")&&f.querySelector("figcaption a")&&f.querySelector("svg"))}).map(f=>f.id).join()`);
  check("每張圖都有圖形、程式連結、怎麼看、結論", incomplete === "" && await js(`document.querySelectorAll("figure").length`) === 9, "9 張圖");

  const before = await js(`document.querySelector("#f-dist svg").innerHTML.length`);
  await js(`(()=>{const s=document.querySelector("#var");s.value="sysBP";s.dispatchEvent(new Event("change"))})()`);
  check("下拉選單切換變項後圖形改變", await js(`document.querySelector("#f-dist svg").getAttribute("aria-label")`) === "sysBP 分組分布", String(before));
  for (const [name, sel, fx] of [["圖 1", "#f-outcome [data-tip]"], ["圖 2", "#f-missing [data-tip]", .05], ["圖 3", "#f-dist [data-tip]:nth-of-type(1)"],
    ["圖 4", "#f-issues [data-tip]", .05], ["圖 5", "#f-clean [data-tip]", .05], ["圖 6", "#f-flags [data-tip]", .05],
    ["圖 7", "#f-rounds [data-tip]"], ["圖 8", "#f-compare circle[data-tip]"], ["圖 9", "#rochit", .3]]) {
    const tip = await hover(sel === "#f-dist [data-tip]:nth-of-type(1)" ? "#f-dist rect[data-tip]" : sel, fx);
    check(`${name} 滑鼠提示`, tip.length > 0, tip.slice(0, 50));
  }
  await click("#f-outcome details summary");
  check("「在此檢視程式碼」可展開", await js(`document.querySelector("#f-outcome details").open`));
  const text = await js(`document.body.textContent`);
  const want = [test.test_auc.toFixed(3), test.ci95_low.toFixed(3), test.ci95_high.toFixed(3), (+tsv[0][3]).toFixed(4), (+tsv.at(-1)[3]).toFixed(4)];
  check("頁面顯示的 AUC 與輸出檔一致", want.every(v => text.includes(v)), want.join("、"));
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 800, deviceScaleFactor: 1, mobile: true });
  await sleep(300);
  const over = await js(`document.documentElement.scrollWidth-innerWidth`);
  check("窄螢幕沒有整頁水平溢出", over <= 0, `超出 ${over}px`);
  check("沒有 JavaScript 錯誤", !errors.length, errors.join("; "));
  await send("Browser.close"); ws.close();
} finally {
  await sleep(500);
  if (proc.exitCode === null) proc.kill();
}
console.log(failed ? `共 ${failed} 項失敗` : "全部通過");
process.exitCode = failed ? 1 : 0;
