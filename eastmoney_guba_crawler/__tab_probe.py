import os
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
    hits = []
    def on_response(resp):
        url = resp.url
        if any(k in url for k in ["api/getData", "gbapi", "f_140", "list,603019_140", "article", "comment"]):
            hits.append((resp.request.method, resp.request.resource_type, resp.status, url))
    page.on("response", on_response)
    page.goto("https://guba.eastmoney.com/list,603019,f_140.html", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(5000)
    print('before_click_title', page.title())
    print('before_has_卸载', '卸载潮来了' in page.content())
    print('before_has_对标', '对标SpaceX' in page.content())
    for txt in ['最新发帖','最新评论']:
        try:
            page.get_by_text(txt, exact=True).click(timeout=5000)
            page.wait_for_timeout(5000)
            print('clicked', txt)
            print('url_after', page.url)
            print('has_卸载', '卸载潮来了' in page.content())
            print('has_对标', '对标SpaceX' in page.content())
        except Exception as exc:
            print('click_fail', txt, repr(exc))
    print('responses')
    for item in hits[:200]:
        print(item)
    browser.close()
