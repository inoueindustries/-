# 筋トレクエスト（iPhone アプリ版）

スマホ保存版（`../app/`）を Capacitor で iPhone アプリにする。アプリの中身は `../app/` と同じ。

アプリだけの機能：

- 記録を OS が消さない保存場所（Preferences）にもしまう。ブラウザの保存領域が消えても、ひらいたときに自動で戻る
- バックアップと CSV を「共有」シートで渡せる（ファイル・LINE・メール・AirDrop）
- 毎日きまった時間に「きょうの しゅぎょう」の通知
- レベルアップで ブルッと ふるえる
- 体重の 自動きろく：ヘルスケアから とりこむ（体重計の アプリが ヘルスケアと つながっていれば、アプリを ひらくたびに 新しい 体重が 入る）、体重計の 画面や 体組成アプリの スクショから 数字を 読む（iPhone の中の 文字読みとり。写真は 外に 送らない。`plugins/vision-ocr/`）
- ネットがなくても動く

## Mac でやること（はじめの1回）

### 0. 準備するもの

- Xcode（App Store から。最新版にしておく）
- Node.js 22 以上
  - ターミナルで `node -v` を打って `v22.…` 以上が出れば OK
  - 出なければ https://nodejs.org/ja から「LTS」をダウンロードして入れる
- iPhone 本体と USB ケーブル（自分の iPhone で試すとき）

### 1. このリポジトリを Mac に持ってくる

ターミナルで（どこでもよい。ここではホームの下に作る）：

```
cd ~
git clone https://github.com/inoueindustries/-.git muscle-quest
cd muscle-quest/ios-app
```

※ git を初めて使うと「コマンドライン・デベロッパツールを入れますか」と聞かれることがある。「インストール」を押し、終わったら同じコマンドをもう一度打つ。

### 2. アプリのひな形を作る

```
npm install
npm run setup
npm run open
```

`npm run setup` がやること：

1. `../app` を `www` にコピーする
2. iOS のプロジェクト（`ios/`）を作る
3. アイコン・起動画面を `assets/` から作る
4. Info.plist に「暗号化は使っていない」を書く

`npm run open` で Xcode が開く。

### 2.5 ヘルスケアを つかえるように する（はじめの1回）

体重を ヘルスケアから とりこむために、Xcode で 1つだけ 設定する。

1. 左の一覧で いちばん上の「App」→「Signing & Capabilities」タブ
2. 左上の「＋ Capability」を おす →「HealthKit」を ダブルクリック
3. 「HealthKit」の 欄が ふえれば OK（下の チェックは つけなくて よい）

### 3. 自分の iPhone で動かす

1. Xcode の左の一覧で一番上の「App」を選ぶ →「Signing & Capabilities」タブ
2. 「Team」で自分の Apple ID を選ぶ
   - 出てこなければ「Add an Account…」でサインインする
   - 無料の Apple ID でも、自分の iPhone で試すことはできる（7日ごとに入れ直しが必要）
3. 「Bundle Identifier」が `com.inoueindustries.musclequest` になっている
   - 「すでに使われている」と出たら、末尾を変える（例：`.musclequest2`）
4. iPhone をケーブルでつなぐ。Xcode の上のまん中で、つないだ iPhone を選ぶ
5. ▶（Run）を押す
6. はじめての iPhone では、iPhone 側で2つ設定する
   - 「設定 → プライバシーとセキュリティ → デベロッパモード」をオン（再起動する）
   - 「設定 → 一般 → VPNとデバイス管理」で自分の Apple ID を「信頼」

シミュレーター（Mac の画面上の iPhone）で試すなら、4 で「iPhone 16」などを選んで ▶。

## App Store に出す

App Store Connect に入れる文（名前・説明・キーワード・審査メモ など）は `store/metadata.md`、スクリーンショットは `store/screenshots/`（6.9インチ・6枚）にある。

### 1. 先に すませること（あなた）

- [ ] Apple Developer Program に登録（https://developer.apple.com/programs/ 。年会費。個人で登録すると 販売元に本名が出る）
- [ ] お問い合わせフォームを作って URL を決める → その URL を `筋トレ冒険者ステータス/local/contact.txt` に1行で書く（Claude に頼めば 入れてくれる）。サポートページ・プライバシーポリシーに 出る
- [ ] 公開ページが開くか確かめる：サポート https://inoueindustries.github.io/-/app/support.html 、プライバシー https://inoueindustries.github.io/-/app/privacy.html

### 2. Xcode でアプリを登録する

1. 登録が終わったら、Xcode の「App」→「Signing & Capabilities」→「Team」を、Personal Team から **有料登録した チーム** に切りかえる
2. 「Bundle Identifier」は `com.inoueindustries.musclequest` のまま（使えないと出たら 末尾を変える）
3. 「General」タブの「Version」が 1.0、「Build」が 1 になっているのを確かめる

### 3. App Store Connect でアプリを作る

https://appstoreconnect.apple.com →「アプリ」→「＋」→「新規App」

| 項目 | 入れるもの |
|---|---|
| プラットフォーム | iOS |
| 名前 | 筋トレクエスト |
| 主言語 | 日本語 |
| バンドルID | Xcode と同じもの（一覧に出ないときは developer.apple.com の「Identifiers」で先に登録する） |
| SKU | musclequest001 など自由 |
| ユーザアクセス | アクセス制限なし |

### 4. アップロードする

1. Xcode の上のまん中で「Any iOS Device (arm64)」をえらぶ
2. メニュー「Product → Archive」
3. 終わると Organizer が開く →「Distribute App」→「App Store Connect」→ 案内どおり進める
4. 30分〜1時間ほどで App Store Connect の「TestFlight」タブにビルドが出る。自分の iPhone の「TestFlight」アプリで試せる

### 5. 審査に出す

`store/metadata.md` の内容を App Store Connect の各画面に入れて、スクリーンショットをドラッグする。ビルドを選んで「審査へ提出」。審査は ふつう 1〜3日。

- 「Appのプライバシー」は「データを収集しない」
- 「審査に関する情報」のメモは `store/metadata.md` の英文をそのまま
- 落ちたときは、Apple からの メッセージを そのまま Claude に見せれば 直し方を 考える

## アプリを新しくするとき

アプリの中身（`../app/`）が変わったら：

```
cd ~/muscle-quest
git pull
cd ios-app
npm install
npm run sync
```

（`npm install` は 新しい部品が 足されたときに 必要。毎回 打っても 問題ない）

そのあと：

1. Xcode で「App → General」の「Version」（例：1.0.1）か「Build」（例：2）を1つ上げる
2. 「Product → Archive」からアップロードし直す

## ファイル

- `capacitor.config.json`：アプリの ID・名前・背景色
- `assets/`：アイコン（1024×1024、透明なし）と起動画面の元絵
- `scripts/copy-web.mjs`：`../app` を `www` にコピー
- `scripts/patch-ios.mjs`：Info.plist に書きこむ
- `ios/`・`www/`・`node_modules/` は Mac の中で作るので、git には入れない
