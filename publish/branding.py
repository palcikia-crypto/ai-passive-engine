"""
Оформление канала: название, описание и аватар от имени бота-админа.
Идемпотентно — можно запускать каждый день.

    TG_BOT_TOKEN=... TG_CHAT_ID=@channel python publish/branding.py
"""

import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.telegram.org/bot{token}/{method}"

BRAND_TITLE = "PROFIT ENGINE | Доход на автопилоте"
BRAND_DESC = ("⚡ Контент-машина: посты и Shorts каждый день — на автомате\n"
              "💰 Схемы заработка без вложений • гайды • ИИ-инструменты\n"
              "🤖 Бот с партнёркой 30%: /start в боте из закрепа\n"
              "🎁 Бесплатный гайд «Машина за вечер» — в боте")


def api(token, method, **params):
    req = urllib.request.Request(
        API.format(token=token, method=method),
        data=json.dumps(params).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def main():
    token = os.environ.get("TG_BOT_TOKEN")
    chat_id = os.environ.get("TG_CHAT_ID")
    if not token or not chat_id:
        print("Нет TG_BOT_TOKEN или TG_CHAT_ID — пропуск")
        return
    for method, params in (("setChatTitle", {"title": BRAND_TITLE}),
                           ("setChatDescription", {"description": BRAND_DESC})):
        try:
            r = api(token, method, chat_id=chat_id, **params)
            print(method, "OK" if r.get("ok") else json.dumps(r)[:120])
        except Exception as e:
            print(method, "fail:", str(e)[:120])
    photo = os.path.join(ROOT, "branding", "channel_avatar.jpg")
    if os.path.exists(photo):
        try:
            body = ("--BND\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n"
                    + chat_id + "\r\n"
                    "--BND\r\nContent-Disposition: form-data; name=\"photo\"; "
                    "filename=\"avatar.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").encode()
            with open(photo, "rb") as f:
                body += f.read()
            body += b"\r\n--BND--\r\n"
            req = urllib.request.Request(
                API.format(token=token, method="setChatPhoto"), data=body,
                headers={"Content-Type": "multipart/form-data; boundary=BND"},
                method="POST")
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.loads(r.read().decode())
            print("setChatPhoto", "OK" if res.get("ok") else json.dumps(res)[:120])
        except Exception as e:
            print("setChatPhoto fail:", str(e)[:120])


if __name__ == "__main__":
    main()
