"""定時重新載入雲科大 TOEIC 頁面。可自動登入，失敗時改由使用者手動登入。

測試（每 1 分鐘）：python refresh.py --minutes 1
正式（每 20 分鐘）：python refresh.py
儲存帳密：python refresh.py --save-login
刪除帳密：python refresh.py --delete-login
"""
import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from keyring.errors import KeyringError
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright

import login

DEFAULT_URL = (
    "https://www.assessment.yuntech.edu.tw"
    "/Courses/new_toeic/elective_simulation.aspx?tid=2473"
)
DEFAULT_MINUTES = 20.0
PROFILE_DIR = Path(__file__).resolve().parent / "chrome_profile"


def log(message: str) -> None:
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}", flush=True)


def positive_minutes(text: str) -> float:
    value = float(text)
    if not 0 < value <= 1440:
        raise argparse.ArgumentTypeError("分鐘數必須大於 0 且不超過 1440")
    return value


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="定時重新載入網頁")
    parser.add_argument("--minutes", type=positive_minutes, default=DEFAULT_MINUTES,
                        help="刷新間隔（分鐘），預設 20")
    parser.add_argument("--url", default=DEFAULT_URL, help="要刷新的網址")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save-login", action="store_true", help="儲存自動登入的帳密")
    group.add_argument("--delete-login", action="store_true", help="刪除已儲存的帳密")
    return parser.parse_args()


def open_target(page: Page, url: str) -> bool:
    """載入目標頁；成功回傳 True，網路、憑證或 HTTP 錯誤回傳 False。"""
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    except PlaywrightError as error:
        if page.is_closed():
            raise
        log(f"載入失敗：{error.message.splitlines()[0]}")
        return False
    if response is not None and response.status >= 400:
        log(f"載入失敗：HTTP {response.status}")
        return False
    return True


def needs_login(page: Page, url: str) -> bool:
    """被轉到其他頁面，或畫面上有密碼欄位，就視為尚未登入。"""
    moved = urlsplit(page.url).path.lower() != urlsplit(url).path.lower()
    return moved or page.locator("input[type=password]:visible").count() > 0


def wait_for_user(page: Page, url: str) -> None:
    """等使用者登入，直到目標頁能正常開啟。"""
    while True:
        print("\a", end="")
        input(">>> 請在 Chrome 視窗完成登入，完成後回到這裡按 Enter：")
        if open_target(page, url) and not needs_login(page, url):
            log("已進入目標頁面")
            return
        log(f"仍未進入目標頁面，目前在：{page.url.split('?')[0]}")


def ensure_login(page: Page, url: str, credentials: login.Credentials | None) -> None:
    """自動登入一次；未設定帳密或失敗時改為等待手動登入。"""
    if credentials is not None:
        log("嘗試自動登入")
        reason = login.try_login(page, credentials)
        if reason is None:
            if open_target(page, url) and not needs_login(page, url):
                log("自動登入成功")
                return
            reason = "送出後仍未進入目標頁面，請確認帳密是否正確"
        log(f"自動登入失敗：{reason}")
    wait_for_user(page, url)


def refresh_forever(
    page: Page, url: str, minutes: float, credentials: login.Credentials | None
) -> None:
    count = 0
    while True:
        next_time = datetime.now() + timedelta(minutes=minutes)
        log(f"下次刷新：{next_time:%H:%M:%S}")
        page.wait_for_timeout(minutes * 60_000)
        if not open_target(page, url):
            continue  # 暫時性錯誤，下一輪再試
        if needs_login(page, url):
            log("登入已失效，需要重新登入")
            ensure_login(page, url, credentials)
        count += 1
        log(f"第 {count} 次刷新成功：{page.title().strip()}")


def main() -> int:
    args = parse_args()
    try:
        if args.save_login:
            login.save_credentials()
            log("帳密已存入 Windows 認證管理員")
            return 0
        if args.delete_login:
            login.delete_credentials()
            log("已刪除儲存的帳密")
            return 0
        credentials = login.load_credentials()
        log("自動登入：" + ("已啟用" if credentials else "未設定，使用手動登入"))
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                str(PROFILE_DIR), channel="chrome", headless=False, no_viewport=True
            )
            page = context.pages[0] if context.pages else context.new_page()
            log(f"每 {args.minutes:g} 分鐘刷新一次，按 Ctrl+C 結束")
            if not open_target(page, args.url):
                wait_for_user(page, args.url)
            elif needs_login(page, args.url):
                ensure_login(page, args.url, credentials)
            refresh_forever(page, args.url, args.minutes, credentials)
    except (KeyboardInterrupt, EOFError):
        log("已停止")
    except (ValueError, KeyringError) as error:
        log(f"帳密設定錯誤：{error}")
        return 1
    except PlaywrightError as error:
        log(f"瀏覽器已關閉或發生錯誤：{error.message.splitlines()[0]}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
