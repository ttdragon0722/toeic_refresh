"""自動登入：帳密存放於 Windows 認證管理員，只在雲科大 HTTPS 頁面填入。"""
import getpass
import json
import re
from typing import NamedTuple
from urllib.parse import urlsplit

import keyring
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

SERVICE = "toeic_refresh"
ENTRY = "login"
TRUSTED_DOMAIN = "yuntech.edu.tw"
PASSWORD = "input[type=password]:visible"
TEXT_INPUTS = (
    "input:not([type]):visible, input[type=text]:visible, "
    "input[type=email]:visible, input[type=tel]:visible"
)
BUTTONS = "button:visible, input[type=submit]:visible, input[type=button]:visible, input[type=image]:visible"
LOGIN_WORDS = re.compile(r"登\s*入|log\s*-?in|sign\s*-?in", re.IGNORECASE)
CAPTCHA_WORDS = re.compile(r"驗證碼|captcha|verification code", re.IGNORECASE)


class Credentials(NamedTuple):
    username: str
    password: str

    def __repr__(self) -> str:
        return "Credentials(***)"  # 避免帳密意外出現在錯誤訊息


def save_credentials() -> None:
    username = input("帳號：").strip()
    password = getpass.getpass("密碼（輸入時不會顯示）：")
    if not username or not password:
        raise ValueError("帳號與密碼不可空白")
    keyring.set_password(SERVICE, ENTRY, json.dumps([username, password]))


def load_credentials() -> Credentials | None:
    stored = keyring.get_password(SERVICE, ENTRY)
    return Credentials(*json.loads(stored)) if stored else None


def delete_credentials() -> None:
    if keyring.get_password(SERVICE, ENTRY):
        keyring.delete_password(SERVICE, ENTRY)


def is_trusted(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if host == "127.0.0.1":  # 本機測試用
        return True
    return parts.scheme == "https" and (
        host == TRUSTED_DOMAIN or host.endswith("." + TRUSTED_DOMAIN)
    )


def find_username_index(page: Page) -> int | None:
    """帳號欄是密碼欄之前最後一個文字欄；密碼欄後還有文字欄則可能是驗證碼。"""
    password = page.locator(PASSWORD).element_handle()
    before = page.locator(TEXT_INPUTS).evaluate_all(
        "(inputs, pw) => inputs.map(i => !!(i.compareDocumentPosition(pw) & 4))", password
    )
    return len(before) - 1 if before and all(before) else None


def submit(page: Page) -> None:
    buttons = page.locator(BUTTONS)
    for index in range(buttons.count()):
        button = buttons.nth(index)
        label = button.evaluate("b => [b.innerText, b.value, b.alt, b.id, b.name].join(' ')")
        if LOGIN_WORDS.search(label):
            button.click()
            return
    page.locator(PASSWORD).press("Enter")


def try_login(page: Page, credentials: Credentials) -> str | None:
    """嘗試送出一次登入表單；成功送出回傳 None，否則回傳無法自動登入的原因。"""
    if not is_trusted(page.url):
        return "目前頁面不是雲科大的 HTTPS 網頁"
    try:
        if page.locator(PASSWORD).count() != 1:
            return "找不到唯一的密碼欄位"
        if CAPTCHA_WORDS.search(page.locator("body").inner_text()):
            return "頁面需要驗證碼"
        index = find_username_index(page)
        if index is None:
            return "無法判斷帳號欄位，或頁面需要驗證碼"
        page.locator(TEXT_INPUTS).nth(index).fill(credentials.username)
        page.locator(PASSWORD).fill(credentials.password)
        submit(page)
        page.wait_for_timeout(3_000)
        page.wait_for_load_state("domcontentloaded")
    except PlaywrightError as error:
        if page.is_closed():
            raise
        # 不輸出完整訊息，Playwright 的記錄可能包含填入的內容
        return f"操作登入表單時發生錯誤（{type(error).__name__}）"
    return None
