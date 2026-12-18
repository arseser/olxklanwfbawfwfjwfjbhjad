import json
import time
import random
import re
from flask import Flask, request, render_template
import requests

app = Flask(__name__)


def parse_proxy(raw: str):
    """Поддержка двух форматов:
    1) socks5://user:pass@host:port
    2) socks5://host:port:user:pass
    Возвращает dict для requests.proxies или None.
    """
    raw = (raw or "").strip()
    if not raw:
        return None

    # Формат 1: scheme://user:pass@host:port
    if "@" in raw:
        return {"http": raw, "https": raw}

    # Формат 2: scheme://host:port:user:pass
    m = re.match(r"^(socks5|socks4|http|https)://([^:]+):(\d+):([^:]+):(.+)$", raw)
    if m:
        scheme, host, port, user, password = m.groups()
        built = f"{scheme}://{user}:{password}@{host}:{port}"
        return {"http": built, "https": built}

    # Формат 3: host:port (без авторизации)
    m = re.match(r"^([^:]+):(\d+)$", raw)
    if m:
        host, port = m.groups()
        built = f"http://{host}:{port}"
        return {"http": built, "https": built}

    return None


def build_text(ad: dict) -> str:
    title = ad.get("title", "")
    price = ad.get("price", "")
    url = ad.get("ad_url", "")
    return f"{title}\n{price}\n{url}".strip()


def send_one(session, thread_id, text, cookie, proxies):
    url = f"https://www.olx.bg/api/partner/threads/{thread_id}/messages"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Cookie": cookie,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Origin": "https://www.olx.bg",
        "Referer": "https://www.olx.bg/",
    }
    r = session.post(url, json={"text": text}, headers=headers,
                     proxies=proxies, timeout=30)
    return r.status_code, r.text[:200]


@app.route("/", methods=["GET", "POST"])
def index():
    log = ""
    if request.method == "POST":
        cookie = request.form.get("cookie", "").strip()
        proxy_raw = request.form.get("proxy", "").strip()
        threads_raw = request.form.get("threads", "")
        delay = float(request.form.get("delay", 5) or 5)
        thread_delay = float(request.form.get("thread_delay", 10) or 10)
        f = request.files.get("adsfile")

        if not cookie or not f:
            return render_template("index.html",
                                   log="Ошибка: Cookie и файл объявлений обязательны")

        try:
            data = json.loads(f.read().decode("utf-8"))
            ads = list(data.values()) if isinstance(data, dict) else data
        except Exception as e:
            return render_template("index.html", log=f"Ошибка разбора JSON: {e}")

        thread_ids = [t.strip() for t in threads_raw.split(",") if t.strip()]
        if not thread_ids:
            return render_template("index.html",
                                   log="Ошибка: укажите хотя бы один thread_id")

        proxies = parse_proxy(proxy_raw)
        if proxy_raw and not proxies:
            return render_template("index.html",
                                   log=f"Ошибка: не удалось разобрать прокси: {proxy_raw}")

        session = requests.Session()
        lines = []

        for ti, tid in enumerate(thread_ids):
            for ai, ad in enumerate(ads):
                text = build_text(ad)
                if not text:
                    continue
                try:
                    code, body = send_one(session, tid, text, cookie, proxies)
                    lines.append(f"[thread {tid}] {code} | {text[:60]}... | {body}")
                    if code == 429:
                        lines.append("触发限流，等待 60 秒")
                        time.sleep(60)
                    elif code in (401, 403):
                        lines.append("Cookie 失效或被拒绝，停止")
                        return render_template("index.html", log="\n".join(lines))
                except Exception as e:
                    lines.append(f"[thread {tid}] исключение: {e}")

                is_last = (ti == len(thread_ids) - 1) and (ai == len(ads) - 1)
                if not is_last:
                    wait = delay + random.uniform(0, 2)
                    lines.append(f"⏳ пауза {wait:.1f} сек...")
                    time.sleep(wait)

            if ti < len(thread_ids) - 1:
                lines.append(f"⏳ пауза между thread {thread_delay} сек...")
                time.sleep(thread_delay)

        log = "\n".join(lines)

    return render_template("index.html", log=log)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
