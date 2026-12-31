// 獨立核對：逐格比較原始檔與清理後檔案，差異必須和修改明細完全一致。
// 執行方式（專案根目錄）：node src/check_clean.mjs 1
import { readFileSync } from "node:fs";

const v = process.argv[2];
const read = p => readFileSync(p, "utf8").replace(/^\uFEFF/, "").split(/\r\n|\r|\n/).filter(Boolean).map(l => l.split(","));
const a = read("data/framingham.csv");
const b = read(`QC/framingham_clean_v${v}.csv`);
const log = read(`QC/逐格修改明細_v${v}.csv`).slice(1);
let failed = 0;
const check = (name, ok, detail = "") => { if (!ok) failed++; console.log(`${ok ? "通過" : "失敗"}｜${name}${detail ? "｜" + detail : ""}`); };

check("列數與欄位一致", a.length === b.length && a[0].join() === b[0].join(), `${b.length - 1} 列 × ${b[0].length} 欄`);
const diffs = [];
for (let i = 1; i < a.length; i++)
  for (let j = 0; j < a[0].length; j++)
    if (a[i][j] !== b[i][j]) diffs.push([String(i), a[0][j], a[i][j], b[i][j]].join("|"));
const logged = log.map(r => r.slice(0, 4).join("|"));
check("實際差異與逐格修改明細完全一致", diffs.sort().join() === logged.sort().join(), `差異 ${diffs.length} 格、明細 ${logged.length} 筆`);
const full = t => t.slice(1).filter(r => !r.includes("NA") && !r.includes("")).length;
console.log(`完整列數（獨立計算）：清理前 ${full(a)}，清理後 ${full(b)}`);
process.exitCode = failed ? 1 : 0;
