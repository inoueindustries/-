// 料理の写真 → 栄養の推定。中継サーバー（worker.ts）と 精度テスト（test/accuracy.ts）の 両方で つかう。
import Anthropic from "@anthropic-ai/sdk";

export type MealItem = { name: string; grams: number; kcal: number; p: number; f: number; c: number; fiber: number; salt: number };
export type MealResult = {
  menu: string;            // アプリの「メニュー」欄に 入れる 文（例：「白米・鶏の照り焼き・味噌汁」）
  items: MealItem[];
  total: { kcal: number; p: number; f: number; c: number; fiber: number; salt: number };
  confidence: "high" | "medium" | "low";
  note: string;            // 見えにくい所・推定の 前提（短く）
};
export type Analysis = { result: MealResult; model: string; usage: { input: number; output: number; cacheRead: number }; ms: number };

// アプリの 食材マスタ（1回量あたり）。数字の 目安として わたす（毎回 同じ文なので キャッシュが きく）
const FOOD_HINTS = `白米 茶わん1杯150g 234kcal P3.8 F0.5 C55.7 / 玄米 150g 228kcal P4.2 F1.5 C53.4 / 食パン6枚切り1枚60g 149kcal P5.3 F2.5 C27.8
そば(ゆで)1玉200g 260kcal P9.6 F2 C52 / うどん(ゆで)1玉230g 219kcal P6 F0.9 C49.7 / オートミール30g 105kcal P4.1 F1.7 C20.7
鶏むね(皮なし)100g 105kcal P23.3 F1.9 / 鶏もも(皮つき)100g 190kcal P16.6 F14.2 / ささみ1本50g 49kcal P12 / 豚もも100g 171kcal P20.5 F10.2
牛もも100g 196kcal P19.5 F13.3 / 鮭1切れ80g 106kcal P17.8 F3.3 / サバ水煮缶 固形150g 260kcal P31 F16 / ツナ水煮70g 50kcal P11.2
卵1個50g 71kcal P6.1 F5.1 / 納豆1パック 90kcal P7.4 F4.5 C6 / 豆腐(絹)150g 84kcal P8 F5.3 / 豆腐(木綿)150g 110kcal P10.5 F7.4
プロテイン1杯30g 120kcal P24 / ギリシャヨーグルト100g 90kcal P10 / 牛乳200ml 126kcal P6.6 F7.6 C9.6 / 味噌汁1杯 40kcal 塩分1.5
ブロッコリー100g 30kcal P3.9 / サラダ100g 20kcal / バナナ1本 93kcal C22.5 / ビール350ml 140kcal C10.9`;

const SYSTEM = `あなたは日本の管理栄養士です。食事の写真を見て、写っている料理・食品ごとに量（g）と栄養（エネルギーkcal、たんぱく質P・脂質F・炭水化物C・食物繊維・食塩相当量 g）を推定します。
- 日本食品標準成分表と、一般的な外食・コンビニ商品の表示を目安にしてください。下の「よく使う食材」の数字も参考にしてください。
- 食器の大きさ・箸・手などから量を見積もってください。パッケージの栄養成分表示が読めるときは、その数字を優先してください。
- 見えない部分（ごはんの下の具、ソースの油など）は一般的な作り方で補い、note に一言書いてください。
- 写真に食べ物がないときは items を空にし、confidence を low にしてください。
- menu は アプリにそのまま入れる短い日本語（例：「白米・鶏の照り焼き・味噌汁」）。
- total は items の合計と一致させてください。数字は小数1けたまで。

よく使う食材（1回量あたり）：
${FOOD_HINTS}`;

const num = { type: "number" } as const;
export const MEAL_SCHEMA = {
  type: "object",
  additionalProperties: false,
  required: ["menu", "items", "total", "confidence", "note"],
  properties: {
    menu: { type: "string" },
    items: {
      type: "array",
      items: {
        type: "object", additionalProperties: false,
        required: ["name", "grams", "kcal", "p", "f", "c", "fiber", "salt"],
        properties: { name: { type: "string" }, grams: num, kcal: num, p: num, f: num, c: num, fiber: num, salt: num },
      },
    },
    total: {
      type: "object", additionalProperties: false,
      required: ["kcal", "p", "f", "c", "fiber", "salt"],
      properties: { kcal: num, p: num, f: num, c: num, fiber: num, salt: num },
    },
    confidence: { type: "string", enum: ["high", "medium", "low"] },
    note: { type: "string" },
  },
} as const;

export const MODELS = { haiku: "claude-haiku-5-5", sonnet: "claude-sonnet-5-5", opus: "claude-opus-5-5" } as const;
export type ModelKey = keyof typeof MODELS;

export class MealError extends Error {
  code: "refusal" | "bad_output" | "no_image";
  constructor(message: string, code: "refusal" | "bad_output" | "no_image") { super(message); this.code = code; }
}

/** 写真（base64・jpeg/png/webp）を1枚 わたして、栄養の推定を もらう */
export async function analyzeMeal(client: Anthropic, imageBase64: string, mediaType: "image/jpeg" | "image/png" | "image/webp", model: string): Promise<Analysis> {
  if (!imageBase64) throw new MealError("画像がありません", "no_image");
  const t0 = Date.now();
  const params = {
    model,
    max_tokens: 4000,
    system: [{ type: "text" as const, text: SYSTEM, cache_control: { type: "ephemeral" as const } }],
    output_config: { effort: "low" as const, format: { type: "json_schema" as const, schema: MEAL_SCHEMA as unknown as Record<string, unknown> } },
    messages: [{
      role: "user" as const,
      content: [
        { type: "image" as const, source: { type: "base64" as const, media_type: mediaType, data: imageBase64 } },
        { type: "text" as const, text: "この食事の栄養を推定してください。" },
      ],
    }],
  };
  // Sonnet / Opus は 安全のための ことわりが 出たとき、べつの モデルで やりなおす（サーバー側の フォールバック）
  const useFallback = model !== MODELS.haiku;
  const res = useFallback
    ? await client.beta.messages.create({ ...params, betas: ["server-side-fallback-2026-07-01"], fallbacks: "default" })
    : await client.beta.messages.create(params);
  if (res.stop_reason === "refusal") throw new MealError("この写真は解析できませんでした", "refusal");
  const text = res.content.map((b) => (b.type === "text" ? b.text : "")).join("");
  let result: MealResult;
  try { result = JSON.parse(text) as MealResult; } catch { throw new MealError("解析結果を読めませんでした", "bad_output"); }
  const u = res.usage;
  return {
    result, model: res.model, ms: Date.now() - t0,
    usage: { input: (u.input_tokens ?? 0) + (u.cache_creation_input_tokens ?? 0) + (u.cache_read_input_tokens ?? 0), output: u.output_tokens ?? 0, cacheRead: u.cache_read_input_tokens ?? 0 },
  };
}

// 料金（USD / 100万トークン）：2026年11月時点の料金表。キャッシュ読みこみは 入力の 1/10 で 計算
export const PRICE: Record<string, { in: number; out: number }> = {
  "claude-haiku-5-5": { in: 0.10, out: 0.50 },
  "claude-sonnet-5-5": { in: 2, out: 10 },
  "claude-opus-5-5": { in: 4, out: 20 },
};
export function costUsd(a: Analysis): number {
  const p = PRICE[a.model] ?? PRICE[MODELS.sonnet];
  const fresh = a.usage.input - a.usage.cacheRead;
  return (fresh * p.in + a.usage.cacheRead * p.in * 0.1 + a.usage.output * p.out) / 1e6;
}
