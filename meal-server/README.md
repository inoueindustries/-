# 料理の写真 → 栄養の推定（中継サーバー）

アプリ → この中継サーバー（Cloudflare Workers）→ Claude。Claude の API キーは このサーバーにだけ おく（アプリの中には 入れない）。

- `src/analyze.ts`：写真1枚を Claude に わたして、料理ごとの 量と 栄養（kcal・P・F・C・食物繊維・塩分）、アプリに 入れる「メニュー」の 文を もらう。答えの 形は JSON スキーマで 固定。アプリの 食材マスタの 数字を 目安として わたす（毎回 同じ文なので キャッシュが きく）。Sonnet・Opus は 安全のための ことわりが 出たとき べつの モデルで やりなおす（サーバー側の フォールバック）
- `src/worker.ts`：`POST /v1/meal`。合言葉（X-App-Token）と 端末ID（X-Device-Id）を たしかめ、1台 1日 `DAILY_LIMIT` 枚まで（KV で かぞえる）。サブスクの 確認は アプリ内課金を 入れるときに 足す
- `test/`：精度テスト

## 精度テスト

1. 写真を `test/photos/` に 入れる（jpg・png・heic）。正解が わかる写真は `test/truth.csv` に 書く（`file,kcal,p,f,c,memo`。file は 拡張子なしの ファイル名）
2. `npm run prepare-photos`（アプリと 同じ 大きさに そろえる。Mac は 何も 入れなくて よい）
3. `ANTHROPIC_API_KEY` を 用意して `npm run test:accuracy`（`-- haiku,sonnet` のように モデルを えらべる）
4. `test/results.html` に 写真と 各モデルの 推定が ならぶ。ターミナルに 誤差・1枚の 料金・時間の まとめ

写真・結果は git に 入れない（`.gitignore`）。

## 公開（Cloudflare）

1. `npx wrangler login`
2. `npx wrangler kv namespace create USAGE` → 出た id を `wrangler.toml` に
3. `npx wrangler secret put ANTHROPIC_API_KEY`、`npx wrangler secret put APP_TOKEN`
4. `wrangler.toml` の `MODEL` を テストで えらんだ モデルに → `npm run deploy`
