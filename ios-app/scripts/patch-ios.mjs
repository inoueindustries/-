// Info.plist に「暗号化は使っていない」を書く（App Store に出すたびの質問が なくなる）。名前は 筋トレクエスト
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const here = dirname(dirname(fileURLToPath(import.meta.url)));
const f = join(here, 'ios', 'App', 'App', 'Info.plist');
if (!existsSync(f)) { console.error('Info.plist が ありません（npx cap add ios の あとに 実行）'); process.exit(1); }
let s = readFileSync(f, 'utf8');
const add = (key, xml) => { if (!s.includes('<key>' + key + '</key>')) s = s.replace(/<\/dict>\s*<\/plist>\s*$/, '\t<key>' + key + '</key>\n\t' + xml + '\n</dict>\n</plist>\n'); };
add('ITSAppUsesNonExemptEncryption', '<false/>');
// ヘルスケア（体重・体脂肪率を 読むだけ）と 写真（体重計の 画面を 読む）の 説明。アプリが はじめて 使うときに 出る
add('NSHealthShareUsageDescription', '<string>体重計の 体重・体脂肪率を ヘルスケアから 読みこんで、からだの きろくに 入れます。</string>');
add('NSHealthUpdateUsageDescription', '<string>このアプリは ヘルスケアに 書きこみません。</string>');
add('NSPhotoLibraryUsageDescription', '<string>体重計や 体組成アプリの 画面の 写真から 数字を 読みとります。写真は スマホの外に 送りません。</string>');
add('NSCameraUsageDescription', '<string>体重計の 画面を 撮って 数字を 読みとります。写真は スマホの外に 送りません。</string>');
s = s.replace(/(<key>CFBundleDisplayName<\/key>\s*<string>)[^<]*(<\/string>)/, '$1筋トレクエスト$2');
// 画面は たて向きだけ（よこ向きの レイアウトは 作っていない）。iPad 用の 向きの 設定は けす
const portrait = '<array>\n\t\t<string>UIInterfaceOrientationPortrait</string>\n\t</array>';
s = s.replace(/(<key>UISupportedInterfaceOrientations<\/key>\s*)<array>[\s\S]*?<\/array>/, '$1' + portrait);
s = s.replace(/\s*<key>UISupportedInterfaceOrientations~ipad<\/key>\s*<array>[\s\S]*?<\/array>/, '');
writeFileSync(f, s);
console.log('Info.plist を なおしました');

// iPhone 専用にする（iPad の スクリーンショットが いらなくなる）
const pj = join(here, 'ios', 'App', 'App.xcodeproj', 'project.pbxproj');
if (existsSync(pj)) {
  let p = readFileSync(pj, 'utf8');
  p = p.replace(/TARGETED_DEVICE_FAMILY = "1,2";/g, 'TARGETED_DEVICE_FAMILY = 1;');
  writeFileSync(pj, p);
  console.log('iPhone 専用に しました');
}
