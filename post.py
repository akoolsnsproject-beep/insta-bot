"""schedule.csv から「今日（日本時間）」の分を探して、Instagram に投稿します。

使うもの（GitHub の Secrets から受け取ります。コードには書きません）
  IG_TOKEN   : Meta のアプリ画面で作ったトークン
               IGAA… で始まる → graph.instagram.com で投稿
               EA…   で始まる → graph.facebook.com で投稿（統合ログイン・Facebookログインのトークン）
               うまくいかないときは、もう一方の入り口でも自動で試します
  IG_USER_ID : Instagram のユーザーID（空なら、トークンから自動で調べます）

DRY_RUN=1 のときは、投稿せずに「何を投稿するか」だけ表示します。
POST_DATE=2026-12-02 のように指定すると、その日の分を使います（試すとき用）。
追加のソフトは不要です（Python に最初から入っている機能だけで動きます）。
"""

import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

IG_API = "https://graph.instagram.com/v23.0"
FB_API = "https://graph.facebook.com/v23.0"
API = IG_API  # トークンの種類を見て main() で切りかえます
HERE = Path(__file__).resolve().parent
JST = timezone(timedelta(hours=9))


def call(method, path, params, quiet=False):
    """Instagram の API を呼びます。トークンは画面（ログ）に出しません。
    quiet=True のときは、断られても止まらずに None を返します。"""
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        if quiet:
            return None
        body = e.read().decode(errors="replace")
        try:
            message = json.loads(body).get("error", {}).get("message", body)
        except ValueError:
            message = body
        sys.exit(f"エラー：Instagram から断られました（{e.code}）：{message}")


def find_account(token, user_id):
    """投稿するアカウントの ID と名前を調べます。
    最初に選んだ入り口でだめなら、もう一方の入り口（instagram / facebook）でも試します。"""
    global API
    first = API
    for host in [first] + [h for h in (IG_API, FB_API) if h != first]:
        API = host
        me = call("GET", "me", {"fields": "user_id,username", "access_token": token}, quiet=True)
        if me and me.get("user_id"):
            return (user_id or str(me["user_id"])), me.get("username", "?")
        if user_id:
            info = call("GET", user_id, {"fields": "username", "access_token": token}, quiet=True)
            if info and info.get("username"):
                return user_id, info["username"]
        if host == FB_API:
            # Facebook ページにつながった Instagram アカウントを探す
            pages = call("GET", "me/accounts",
                         {"fields": "instagram_business_account{id,username}", "access_token": token},
                         quiet=True) or {}
            for page in pages.get("data", []):
                ig = page.get("instagram_business_account")
                if ig:
                    return ig["id"], ig.get("username", "?")
    # どちらでもだめだったときは、断られた理由を表示して止まる
    API = first
    call("GET", "me", {"fields": "id", "access_token": token})
    sys.exit("エラー：トークンから Instagram のアカウントが見つかりませんでした。"
             "IG_USER_ID を Secrets に入れるか、トークンを作り直してください。")


def find_today_rows(date_text):
    with open(HERE / "schedule.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if (r.get("日付") or "").strip() == date_text]


def image_url(file_name):
    repo = os.environ.get("GITHUB_REPOSITORY")  # 例：yourname/insta-bot
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    if not repo:
        repo = "（あなたのGitHub名）/insta-bot"
    path = urllib.parse.quote(f"images/{file_name}")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"


def main():
    date_text = os.environ.get("POST_DATE", "").strip() or datetime.now(JST).strftime("%Y-%m-%d")
    dry_run = os.environ.get("DRY_RUN", "") in ("1", "true", "yes")
    print(f"今日の日付（日本時間）：{date_text}")

    token = os.environ.get("IG_TOKEN", "").strip()
    user_id = os.environ.get("IG_USER_ID", "").strip()

    # トークンの形をざっと確かめる（中身は表示しない）
    global API
    if token:
        extra = [c for c in token if not (c.isascii() and (c.isalnum() or c in "-_."))]
        if extra:
            sys.exit(f"エラー：IG_TOKEN に余分な文字（空白や見えない記号など）が {len(extra)} 個まざっています。"
                     "入れ直してください。")
        API = IG_API if token.startswith("IG") else FB_API

    # トークンがあるときは、使えるかと投稿先のアカウントを先に確かめる
    if token:
        user_id, username = find_account(token, user_id)
        print(f"トークンは使えます（@{username} のアカウント・{API.split('/')[2]} で投稿します）")

    rows = find_today_rows(date_text)
    if not rows:
        print("schedule.csv に今日の分はありません。今日はお休みです。")
        return
    if not dry_run and not token:
        sys.exit("エラー：IG_TOKEN がありません。GitHub の Secrets に入れてください。")

    for row in rows:
        file_name = (row.get("画像") or "").strip()
        caption = (row.get("キャプション") or "").strip()
        if not (HERE / "images" / file_name).is_file():
            sys.exit(f"エラー：images フォルダに「{file_name}」がありません。")
        url = image_url(file_name)
        print(f"画像：{url}")
        print(f"キャプション：\n{caption}\n")

        if dry_run:
            print("（お試しモードなので、投稿はしていません）")
            continue

        # 1. 投稿の下書き（コンテナ）を作る
        container = call("POST", f"{user_id}/media",
                         {"image_url": url, "caption": caption, "access_token": token})
        creation_id = container["id"]

        # 2. Instagram が画像を読み込み終わるまで待つ
        for _ in range(30):
            status = call("GET", creation_id, {"fields": "status_code", "access_token": token})
            code = status.get("status_code")
            if code == "FINISHED":
                break
            if code in ("ERROR", "EXPIRED"):
                sys.exit(f"エラー：画像の読み込みに失敗しました（{code}）。画像のURLを確かめてください。")
            time.sleep(5)
        else:
            sys.exit("エラー：画像の読み込みが終わりませんでした。")

        # 3. 公開する
        result = call("POST", f"{user_id}/media_publish",
                      {"creation_id": creation_id, "access_token": token})
        print(f"投稿しました！（投稿ID：{result.get('id')}）")


if __name__ == "__main__":
    main()
