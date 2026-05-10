import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(root / ".pw-browsers")
os.environ["TEMP"] = str(root / ".tmp")
os.environ["TMP"] = str(root / ".tmp")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--disable-gpu","--no-first-run","--no-default-browser-check"])
    context = browser.new_context(locale="zh-CN", timezone_id="Asia/Shanghai", user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
    page = context.new_page()
    captures = []

    def on_response(resp):
        url = resp.url
        if any(k in url for k in ["api/getData?code=603019", "webarticlelist_api_HighQuality_Articlelist", "userinfo_api_PopUser_GetUserList"]):
            try:
                body = resp.text()
            except Exception as exc:
                body = f"<ERR {exc}>"
            captures.append({"status": resp.status, "url": url, "body": body[:4000]})

    page.on("response", on_response)
    page.goto("https://guba.eastmoney.com/list,603019,f_140.html", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(8000)
    print(json.dumps(captures, ensure_ascii=True))
    browser.close()
