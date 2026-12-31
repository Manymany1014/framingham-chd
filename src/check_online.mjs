// 以未登入身分核對 GitHub 上的內容：報告中的每個程式碼連結、原始資料與機密檔案。
// 執行方式（專案根目錄）：node src/check_online.mjs
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const html = readFileSync("docs/index.html", "utf8");
const D = JSON.parse(html.match(/<script type="application\/json" id="payload">([\s\S]*?)<\/script>/)[1]);
const slug = D.repo.replace("https://github.com/", "");
const headers = { "User-Agent": "generic-client" };
const get = url => fetch(url, { headers, signal: AbortSignal.timeout(20000) });
const rawUrl = url => url.replace("https://github.com/", "https://raw.githubusercontent.com/").replace("/blob/", "/").split("#")[0];
let failed = 0;
const check = (name, ok, detail = "") => { if (!ok) failed++; console.log(`${ok ? "通過" : "失敗"}｜${name}${detail ? "｜" + detail : ""}`); };

// 同一網址只抓一次，分批進行，避免對 GitHub 發出過多請求
const links = Object.values(D.figures).flat();
const pages = [...new Set([...links.map(c => c.url.split("#")[0]), ...D.rounds.map(r => r.url)])];
const status = {}, text = {};
for (let i = 0; i < pages.length; i += 4)
  await Promise.all(pages.slice(i, i + 4).map(async u => {
    try {
      const [page, raw] = await Promise.all([get(u), get(rawUrl(u))]);
      status[u] = page.status; text[u] = raw.ok ? await raw.text() : null;
    } catch (e) { status[u] = e.name; }
  }));
const badPages = pages.filter(u => status[u] !== 200);
check("報告連結的 GitHub 頁面都能開啟", !badPages.length, `${pages.length} 個不重複頁面${badPages.map(u => ` ${status[u]} ${u}`).join("")}`);
const badLines = links.filter(c => text[c.url.split("#")[0]]?.split(/\r?\n/).slice(c.a - 1, c.b).join("\n") !== c.snippet);
check("線上檔案的行號內容與報告相同", !badLines.length, `${links.length} 個連結`);

const data = Buffer.from(await (await get(`https://raw.githubusercontent.com/${slug}/main/data/framingham.csv`)).arrayBuffer());
check("線上原始資料 SHA256 正確", createHash("sha256").update(data).digest("hex") === "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018");
const tree = await (await get(`https://api.github.com/repos/${slug}/git/trees/main?recursive=1`)).json();
const files = (tree.tree ?? []).filter(t => t.type === "blob").map(t => t.path);
check("線上沒有 .env 或金鑰檔", files.length > 0 && !files.some(f => /(^|\/)\.env|\.pem$|\.key$|id_rsa|id_ed25519|_deploy$/.test(f)), `${files.length} 個檔案`);
const need = ["README.md", "data/framingham.csv", "QC/framingham_clean_v1.csv", "QC/資料修改紀錄.md", "QC/逐格修改明細_v1.csv", "q3/model.py", "q3/evaluate.py",
  "q3/test_result.json", "autoresearch/loop-261231-q3/results.tsv", "logs/執行紀錄.md", "outputs/描述性統計報告_v1.html", "outputs/最終報告_v1.html", "docs/index.html"];
const absent = need.filter(f => !files.includes(f));
check("各題繳交檔案都在線上", !absent.length, absent.join("、") || `${need.length} 個`);
console.log(failed ? `共 ${failed} 項失敗` : "全部通過");
process.exitCode = failed ? 1 : 0;
