import time
import random
from playwright.sync_api import sync_playwright


def parse_cookie_string(cookie_str: str) -> list:
    """
    Разбирает строку Cookie из DevTools браузера в список cookie для Playwright.
    Формат: "name1=value1; name2=value2; name3=value3"
    """
    cookies = []
    for part in cookie_str.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, value = part.split("=", 1)
        name = name.strip()
        value = value.strip()
        if not name:
            continue

        cookies.append({
            "name": name,
            "value": value,
            "domain": ".olx.bg",
            "path": "/",
            "secure": True,
            "httpOnly": False,
            "sameSite": "Lax",
        })
    return cookies


def format_message(template: str, ad: dict) -> str:
    return (
        template
        .replace("{title}", str(ad.get("title", "")))
        .replace("{price}", str(ad.get("price", "")))
        .replace("{url}", str(ad.get("ad_url", "")))
    )


def run_campaign(ads, cookie_raw, message_template, base_delay=25):
    sent = 0
    errors = 0
    clean_cookies = parse_cookie_string(cookie_raw)

    if not clean_cookies:
        return {"sent": 0, "errors": len(ads), "auth_error": True,
                "message": "Cookie строка пуста или не содержит валидных cookie"}

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            locale="bg-BG",
        )
        context.add_cookies(clean_cookies)
        page = context.new_page()

        # Проверка авторизации
        try:
            page.goto("https://www.olx.bg/", wait_until="domcontentloaded", timeout=30000)
        except Exception as e:
            browser.close()
            return {"sent": 0, "errors": len(ads), "auth_error": True,
                    "message": f"Не удалось открыть olx.bg: {e}"}

        time.sleep(random.uniform(2, 4))

        if "login" in page.url.lower():
            browser.close()
            return {"sent": 0, "errors": len(ads), "auth_error": True,
                    "message": "Cookie недействительны: OLX перенаправил на страницу входа"}

        for idx, ad in enumerate(ads):
            ad_url = ad.get("ad_url")
            if not ad_url:
                errors += 1
                continue

            text = format_message(message_template, ad)
            print(f"[{idx + 1}/{len(ads)}] {ad_url}")

            try:
                page.goto(ad_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(random.uniform(2.5, 4.5))

                # Закрыть баннер cookie, если есть
                for sel in ["#onetrust-accept-btn-handler", "button:has-text('Приемам')"]:
                    btn = page.locator(sel).first
                    try:
                        if btn.is_visible():
                            btn.click()
                            time.sleep(0.8)
                            break
                    except Exception:
                        pass

                # Прокрутить вниз к блоку контактов
                page.mouse.wheel(0, 500)
                time.sleep(random.uniform(1.0, 2.0))

                # Нажать "Изпрати съобщение", если кнопка есть
                msg_btn = page.locator(
                    "[data-testid='ad-contact-message-button'], "
                    "button:has-text('Изпрати съобщение'), "
                    "a:has-text('Изпрати съобщение')"
                ).first
                try:
                    if msg_btn.is_visible():
                        msg_btn.click()
                        time.sleep(random.uniform(1.5, 2.5))
                except Exception:
                    pass

                # Поле ввода
                textarea = page.locator(
                    "textarea[name='message.text'], "
                    "textarea[data-testid='message-input'], "
                    "textarea"
                ).first
                textarea.wait_for(state="visible", timeout=10000)
                textarea.click()
                textarea.type(text, delay=random.randint(30, 75))
                time.sleep(random.uniform(1.0, 2.0))

                # Кнопка отправки
                send_btn = page.locator(
                    "[data-testid='send-message-button'], "
                    "button[type='submit']:has-text('Изпрати')"
                ).first
                send_btn.click()

                print(f"✅ Отправлено: {ad.get('title', ad_url)}")
                sent += 1

                if idx < len(ads) - 1:
                    sleep_time = base_delay + random.uniform(5, 15)
                    print(f"⏳ Пауза {sleep_time:.1f} сек...")
                    time.sleep(sleep_time)

            except Exception as e:
                print(f"❌ Ошибка на {ad_url}: {e}")
                errors += 1

        browser.close()

    return {"sent": sent, "errors": errors, "auth_error": False}
