// 在無頭 Edge 中實際操作報告，並用原始 CSV 獨立重算數字來核對。
// 執行方式（專案根目錄）：node src/check_report.mjs outputs/描述性統計報告_v1.html
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve, basename } from "node:path";
import { pathToFileURL } from "node:url";

const report = resolve(process.argv[2]);
const shots = resolve("outputs/screenshots");
mkdirSync(shots, { recursive: true });
const tag = basename(report, ".html");

// 獨立重算（不使用 Python 程式的任何結果）
const lines = readFileSync("data/framingham.csv", "utf8").split(/\r\n|\r|\n/).filter(Boolean);
const cols = lines[0].split(",");
const rows = lines.slice(1).map(l => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v === "NA" || v === "" ? null : Number(v)])));
const chd = rows.filter(r => r.TenYearCHD === 1);
const vals = (set, c) => set.map(r => r[c]).filter(v => v !== null);
const mean = a => a.reduce((s, v) => s + v, 0) / a.length;

const edge = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const profile = mkdtempSync(join(tmpdir(), "fhs-edge-"));
const proc = spawn(edge, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0;
const check = (name, ok, detail = "") => { if (!ok) failed++; console.log(`${ok ? "通過" : "失敗"}｜${name}${detail ? "｜" + detail : ""}`); };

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
  const center = async sel => JSON.parse(await js(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});e.scrollIntoView({block:"center"});const r=e.getBoundingClientRect();return JSON.stringify([r.x+r.width/2,r.y+r.height/2])})()`));
  const click = async sel => { const [x, y] = await center(sel); await mouse("mouseMoved", x, y); await mouse("mousePressed", x, y); await mouse("mouseReleased", x, y); await sleep(100); };
  const shot = async name => writeFileSync(join(shots, `${tag}_${name}.png`), Buffer.from((await send("Page.captureScreenshot")).result.data, "base64"));
  const tableRow = (table, first) => js(`(()=>{const r=[...document.querySelectorAll("${table} tr")].find(t=>t.cells[0].textContent.startsWith(${JSON.stringify(first)}));return r?[...r.cells].map(c=>c.textContent).join("|"):""})()`);

  await send("Runtime.enable"); await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1100, height: 900, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: pathToFileURL(report).href });
  await sleep(1500);
  await shot("1_開啟");

  // 全面核對：三個分組的所有連續變項統計值
  const quant = (s, p) => { const h = (s.length - 1) * p, i = Math.floor(h); return s[i] + (h - i) * ((s[i + 1] ?? s[i]) - s[i]); };
  const f = x => Number.isInteger(x) ? String(x) : x.toFixed(2);
  let cells = 0; const bad = [];
  for (const [g, set] of [["all", rows], ["0", rows.filter(r => r.TenYearCHD === 0)], ["1", chd]]) {
    await js(`document.querySelector('#groupBtns button[data-g="${g}"]').click()`);
    const table = JSON.parse(await js(`JSON.stringify([...document.querySelectorAll("#numTable tr")].slice(1).map(r=>[...r.cells].map(c=>c.textContent)))`));
    for (const row of table) {
      const c = row[0].split("（")[0], a = vals(set, c).sort((x, y) => x - y), m = mean(a);
      const sd = Math.sqrt(a.reduce((s, v) => s + (v - m) ** 2, 0) / (a.length - 1));
      const want = [a.length, set.length - a.length, m, sd, a[0], quant(a, .25), quant(a, .5), quant(a, .75), a.at(-1)].map(f);
      want.forEach((w, i) => { cells++; if (w !== row[i + 1]) bad.push(`${g}/${c}/${i}: ${row[i + 1]}≠${w}`); });
    }
  }
  await js(`document.querySelector('#groupBtns button[data-g="all"]').click()`);
  check("摘要統計全部儲存格與獨立重算一致", cells > 0 && !bad.length, `${cells} 格 ${bad.slice(0, 3).join("; ")}`);
  const limits = { age: [20, 100], cigsPerDay: [0, 60], totChol: [100, 400], sysBP: [80, 220], diaBP: [40, 130], BMI: [15, 50], heartRate: [40, 130], glucose: [50, 300] };
  const shown = JSON.parse(await js(`JSON.stringify([...document.querySelectorAll("#range summary b")].map(b=>+b.textContent))`));
  const wantRange = Object.entries(limits).map(([c, [lo, hi]]) => vals(rows, c).filter(v => v < lo || v > hi).length);
  check("各欄超出範圍筆數與獨立重算一致", shown.join() === wantRange.join(), shown.join("、"));

  const tiles = await js(`document.querySelector("#tiles").textContent`);
  check("筆數與 CHD=1 人數", tiles.includes(String(rows.length)) && tiles.includes(String(chd.length)), `${rows.length} / ${chd.length}`);
  const anyMiss = rows.filter(r => Object.values(r).includes(null)).length;
  check("含遺漏值的列數", tiles.includes(String(anyMiss)), String(anyMiss));

  let age = (await tableRow("#numTable", "age")).split("|");
  check("年齡平均（全部）", age[3] === mean(vals(rows, "age")).toFixed(2), age[3]);
  await click('#groupBtns button[data-g="1"]');
  age = (await tableRow("#numTable", "age")).split("|");
  check("點「發生 CHD」後年齡平均改變且正確", age[1] === String(chd.length) && age[3] === mean(vals(chd, "age")).toFixed(2), `n=${age[1]} 平均=${age[3]}`);
  await click('#numTable button[data-k="mean"]');
  const means = await js(`[...document.querySelectorAll("#numTable tr")].slice(1).map(r=>+r.cells[3].textContent)`);
  check("點表頭「平均」後由小到大排序", means.every((v, i) => !i || v >= means[i - 1]));
  await shot("2_分組與排序");

  await js(`(()=>{const s=document.querySelector("#var");s.value="sysBP";s.dispatchEvent(new Event("change"))})()`);
  const tableSum = () => js(`[...document.querySelectorAll("#chartTable tr")].slice(1).reduce((s,r)=>[s[0]+ +r.cells[1].textContent,s[1]+ +r.cells[3].textContent],[0,0]).join()`);
  check("切換變項為 sysBP，各組人數加總正確", await tableSum() === `${vals(rows, "sysBP").length - vals(chd, "sysBP").length},${vals(chd, "sysBP").length}`, await tableSum());
  await click("#mCnt");
  check("切換為人數後座標不再顯示 %", await js(`![...document.querySelectorAll("#chart text")].some(t=>t.textContent.includes("%"))`));
  await click("#mPct");
  const [hx, hy] = await center('#chart .hit[data-i="5"]');
  await mouse("mouseMoved", hx, hy); await sleep(150);
  const tip = await js(`(()=>{const t=document.querySelector("#tip");return t.style.display+"|"+t.textContent})()`);
  check("滑鼠移到長條上出現提示框", tip.startsWith("block|") && tip.includes("sysBP"), tip.replace(/\n/g, " "));
  await shot("3_分組圖與提示");

  await click("#range details:nth-child(4) summary");
  const listed = await js(`document.querySelectorAll("#range details:nth-child(4) table tr").length-1`);
  const sysOut = rows.filter(r => r.sysBP < 80 || r.sysBP > 220).length;
  check("展開 sysBP 超出範圍清單", await js(`document.querySelector("#range details:nth-child(4)").open`) && listed === sysOut, `${listed} 列`);
  await shot("4_展開清單");

  const hyp = rows.filter(r => r.prevalentHyp === 0 && (r.sysBP >= 140 || r.diaBP >= 90)).length;
  const conflictText = await js(`document.querySelector("#conflicts").textContent`);
  check("Hyp=0 但血壓偏高的筆數", conflictText.includes(`${hyp} 筆｜prevalentHyp = 0`), String(hyp));
  const miss = (await tableRow("#missTable", "glucose")).split("|");
  check("glucose 遺漏筆數", miss[1] === String(rows.length - vals(rows, "glucose").length), miss[1]);

  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "dark" }] });
  await center("#var"); await sleep(200); await shot("5_深色模式");
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 800, deviceScaleFactor: 1, mobile: true });
  await sleep(300);
  const over = await js(`document.documentElement.scrollWidth - innerWidth`);
  check("窄螢幕（390px）整頁沒有水平溢出", over <= 0, `超出 ${over}px`);
  check("沒有 JavaScript 錯誤", errors.length === 0, errors.join("; "));
  await send("Browser.close");
  ws.close();
} finally {
  await sleep(500);
  if (proc.exitCode === null) proc.kill();
}
console.log(failed ? `共 ${failed} 項失敗` : "全部通過");
process.exitCode = failed ? 1 : 0;
