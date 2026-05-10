import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(root / ".pw-browsers")
os.environ["TEMP"] = str(root / ".tmp")
os.environ["TMP"] = str(root / ".tmp")

interesting = []
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--disable-gpu","--no-first-run","--no-default-browser-check"])
    context = browser.new_context(locale="zh-CN", timezone_id="Asia/Shanghai", user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
    page = context.new_page()
    def on_response(resp):
        url = resp.url
        rt = resp.request.resource_type
        if any(k in url for k in ["list,603019", "api", "jsonp", "push2", "gbapi", "gubaapi", "comment", "post"]):
            interesting.append((rt, resp.status, url))
    page.on("response", on_response)
    page.goto("https://guba.eastmoney.com/list,603019,f_140.html", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(8000)
    print("RESPONSES")
    for item in interesting[:200]:
        print(item)
    print("TITLE", page.title())
    print("URL", page.url)
    print("CONTENT_HAS_TABLE", "今天收盘拉到94左右" in page.content(), "对标SpaceX" in page.content())
    browser.close()
