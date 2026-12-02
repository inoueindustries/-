// 精度テスト：test/photos-small/*.jpg を 3つの モデルで 解析して、正解（test/truth.csv）と くらべる。
//   node --experimental-strip-types test/accuracy.ts [haiku,sonnet,opus]
// truth.csv：file,kcal,p,f,c,memo（file は 拡張子なし。正解が わからない写真は 書かなくて よい）
// 出力：test/results.json と test/results.html（写真と 各モデルの 推定を ならべた 表）
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import Anthropic from "@anthropic-ai/sdk";
import { analyzeMeal, costUsd, MODELS, type ModelKey, type Analysis } from "../src/analyze.ts";

const here = path.dirname(fileURLToPath(import.meta.url));
const dir = path.join(here, "photos-small");
const keys = ((process.argv[2] || "haiku,sonnet,opus").split(",") as ModelKey[]).filter((k) => k in MODELS);
const files = fs.readdirSync(dir).filter((f) => f.endsWith(".jpg")).sort();
const truth: Record<string, { kcal: number; p: number; f: number; c: number; memo: string }> = {};
const tp = path.join(here, "truth.csv");
if (fs.existsSync(tp)) for (const line of fs.readFileSync(tp, "utf8").split(/\r?\n/).slice(1)) {
  const [file, kcal, p, f, c, ...memo] = line.split(",");
  if (file && kcal) truth[file.trim()] = { kcal: +kcal, p: +p, f: +f, c: +c, memo: memo.join(",") };
}
const client = new Anthropic();
type Row = { file: string; model: ModelKey; a?: Analysis; err?: string; cost?: number };
const rows: Row[] = [];
const jobs = files.flatMap((file) => keys.map((model) => ({ file, model })));
let i = 0;
async function worker() {
  while (i < jobs.length) {
    const j = jobs[i++];
    const b64 = fs.readFileSync(path.join(dir, j.file)).toString("base64");
    try { const a = await analyzeMeal(client, b64, "image/jpeg", MODELS[j.model]); rows.push({ ...j, a, cost: costUsd(a) }); process.stdout.write("."); }
    catch (e) { rows.push({ ...j, err: String((e as Error).message || e) }); process.stdout.write("x"); }
  }
}
await Promise.all([worker(), worker(), worker()]);
console.log();
fs.writeFileSync(path.join(here, "results.json"), JSON.stringify(rows, null, 1));

// まとめ：正解との ずれ（平均の 絶対誤差と 割合）、1枚の 料金、時間
const YEN = 150;
const summary = keys.map((k) => {
  const rs = rows.filter((r) => r.model === k && r.a);
  const withT = rs.filter((r) => truth[r.file.replace(/\.jpg$/, "")]);
  const err = (key: "kcal" | "p" | "f" | "c") => {
    if (!withT.length) return null;
    const ab = withT.map((r) => Math.abs(r.a!.result.total[key] - truth[r.file.replace(/\.jpg$/, "")][key]));
    const pc = withT.map((r) => { const t = truth[r.file.replace(/\.jpg$/, "")][key]; return t > 0 ? Math.abs(r.a!.result.total[key] - t) / t : 0; });
    return { mae: ab.reduce((x, y) => x + y, 0) / ab.length, pct: pc.reduce((x, y) => x + y, 0) / pc.length };
  };
  const cost = rs.reduce((x, r) => x + (r.cost || 0), 0) / Math.max(1, rs.length);
  return { model: MODELS[k], n: rs.length, failed: rows.filter((r) => r.model === k && r.err).length, withTruth: withT.length,
    kcal: err("kcal"), p: err("p"), f: err("f"), c: err("c"),
    yenPerPhoto: cost * YEN, yenPer600: cost * YEN * 600, sec: rs.reduce((x, r) => x + r.a!.ms, 0) / Math.max(1, rs.length) / 1000,
    tokensIn: rs.reduce((x, r) => x + r.a!.usage.input, 0) / Math.max(1, rs.length), tokensOut: rs.reduce((x, r) => x + r.a!.usage.output, 0) / Math.max(1, rs.length) };
});
console.table(summary.map((s) => ({ model: s.model, n: s.n, failed: s.failed, "kcal誤差%": s.kcal ? (s.kcal.pct * 100).toFixed(0) : "-", "P誤差g": s.p ? s.p.mae.toFixed(1) : "-",
  "円/枚": s.yenPerPhoto.toFixed(2), "円/600枚": s.yenPer600.toFixed(0), "秒": s.sec.toFixed(1), "入力tok": s.tokensIn.toFixed(0), "出力tok": s.tokensOut.toFixed(0) })));
fs.writeFileSync(path.join(here, "results-summary.json"), JSON.stringify(summary, null, 1));

// 目で くらべる ページ
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]!));
const cell = (r?: Row) => !r ? "<td>-</td>" : r.err ? `<td class=err>${esc(r.err)}</td>` :
  `<td><b>${esc(r.a!.result.menu)}</b><br>${r.a!.result.total.kcal}kcal P${r.a!.result.total.p} F${r.a!.result.total.f} C${r.a!.result.total.c}<br><small>${esc(r.a!.result.items.map((x) => `${x.name} ${x.grams}g`).join("、"))}<br>確度 ${r.a!.result.confidence}・${(r.cost! * YEN).toFixed(2)}円</small></td>`;
const html = `<!doctype html><meta charset=utf-8><title>写真の栄養推定テスト</title><style>body{font-family:system-ui;margin:16px}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:6px;vertical-align:top;font-size:13px;max-width:260px}img{width:200px}.err{color:#b00}</style>
<h1>写真の栄養推定テスト</h1><table><tr><th>写真</th><th>正解</th>${keys.map((k) => `<th>${MODELS[k]}</th>`).join("")}</tr>
${files.map((f) => { const t = truth[f.replace(/\.jpg$/, "")]; return `<tr><td><img src="photos-small/${f}"><br>${f}</td><td>${t ? `${t.kcal}kcal P${t.p} F${t.f} C${t.c}<br><small>${esc(t.memo || "")}</small>` : "-"}</td>${keys.map((k) => cell(rows.find((r) => r.file === f && r.model === k))).join("")}</tr>`; }).join("\n")}
</table>`;
fs.writeFileSync(path.join(here, "results.html"), html);
console.log("→ test/results.html");
