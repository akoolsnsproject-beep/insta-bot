# insta-bot

毎日 夜7時（日本時間）に、`schedule.csv` に書いた「その日の分」を Instagram に自動で投稿します。
動く場所は GitHub Actions（GitHub のクラウド）なので、パソコンを閉じていても投稿されます。

## ファイル
| ファイル | 役割 |
|---|---|
| `schedule.csv` | 投稿の予定表（日付・画像・キャプション） |
| `images/` | 投稿する画像（JPEG） |
| `post.py` | 投稿するプログラム |
| `.github/workflows/post.yml` | 毎日 夜7時に `post.py` を動かす設定 |

## 予定の書き方（schedule.csv）
```
日付,画像,キャプション
2026-12-02,sample1.jpg,"1行目
2行目 #占い"
```
- 日付は `2026-12-02` の形で書きます。
- 画像は `images` フォルダに入れたファイル名を書きます（JPEG）。
- キャプションに改行を入れたいときは、全体を `"` で囲みます。

## 使うSecrets（コードには書きません）
- `IG_TOKEN`：Meta のアプリ画面で作ったトークン
  - `IG…` で始まる → graph.instagram.com、`EA…` で始まる → graph.facebook.com で投稿します（自動で切りかえ）
  - Secrets に入れるときは、トークンをコピーしてから `pbpaste | gh secret set IG_TOKEN --repo akoolsnsproject-beep/insta-bot` を打つと確実です
- `IG_USER_ID`：Instagram のユーザーID（空なら自動で調べます）

## 注意
- リポジトリは Public なので、`images` の画像と `schedule.csv` は誰でも見られます。
- トークンには有効期限（約60日）があります。切れたら作り直して `IG_TOKEN` を入れ直してください。
- 60日間リポジトリに変更がないと、GitHub が毎日の実行を止めることがあります。
