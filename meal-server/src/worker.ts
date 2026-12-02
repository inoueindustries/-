// 中継サーバー（Cloudflare Workers）：アプリ → ここ → Claude。API キーは ここにだけ おく（アプリには 入れない）
//   POST /v1/meal  { image: "<base64>", mediaType: "image/jpeg" }  ヘッダー X-App-Token, X-Device-Id
//   → { ok: true, meal: MealResult, left: 今日 あと何枚 } / { ok: false, error }
// 1台あたり 1日 DAILY_LIMIT 枚まで（KV に 数を おく）。サブスクの 確認は アプリ内課金を 入れるときに 足す
import Anthropic from "@anthropic-ai/sdk";
import { analyzeMeal, MealError } from "./analyze";

export interface Env {
  ANTHROPIC_API_KEY: string;   // wrangler secret put ANTHROPIC_API_KEY
  APP_TOKEN: string;           // wrangler secret put APP_TOKEN（アプリと 同じ 合言葉）
  MODEL: string;               // wrangler.toml の [vars]
  DAILY_LIMIT: string;
  USAGE: KVNamespace;
}

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*" } });

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    if (req.method === "OPTIONS") return new Response(null, { headers: { "access-control-allow-origin": "*", "access-control-allow-headers": "content-type, x-app-token, x-device-id", "access-control-allow-methods": "POST" } });
    const url = new URL(req.url);
    if (url.pathname !== "/v1/meal" || req.method !== "POST") return json({ ok: false, error: "not found" }, 404);
    if (!env.APP_TOKEN || req.headers.get("x-app-token") !== env.APP_TOKEN) return json({ ok: false, error: "unauthorized" }, 401);
    const device = (req.headers.get("x-device-id") || "").slice(0, 64);
    if (!/^[\w-]{8,64}$/.test(device)) return json({ ok: false, error: "bad device id" }, 400);

    let body: { image?: string; mediaType?: string };
    try { body = await req.json(); } catch { return json({ ok: false, error: "bad json" }, 400); }
    const image = body.image || "";
    const mediaType = (["image/jpeg", "image/png", "image/webp"].includes(body.mediaType || "") ? body.mediaType : "image/jpeg") as "image/jpeg" | "image/png" | "image/webp";
    if (!image || image.length > 7_000_000) return json({ ok: false, error: "画像が ないか、大きすぎます" }, 400);

    // 1日の 上限（日本時間で 日を かぞえる）
    const day = new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10);
    const key = `n:${device}:${day}`, limit = Number(env.DAILY_LIMIT || 20);
    const used = Number((await env.USAGE.get(key)) || 0);
    if (used >= limit) return json({ ok: false, error: `きょうの 写真解析は ${limit}枚までです`, left: 0 }, 429);

    try {
      const client = new Anthropic({ apiKey: env.ANTHROPIC_API_KEY });
      const a = await analyzeMeal(client, image, mediaType, env.MODEL);
      await env.USAGE.put(key, String(used + 1), { expirationTtl: 3 * 86400 });
      return json({ ok: true, meal: a.result, left: limit - used - 1 });
    } catch (e) {
      if (e instanceof MealError) return json({ ok: false, error: e.message }, 422);
      if (e instanceof Anthropic.RateLimitError) return json({ ok: false, error: "混みあっています。すこし まってから もういちど" }, 503);
      if (e instanceof Anthropic.APIError) return json({ ok: false, error: "解析サービスに つながりませんでした" }, 502);
      return json({ ok: false, error: "解析に 失敗しました" }, 500);
    }
  },
};
