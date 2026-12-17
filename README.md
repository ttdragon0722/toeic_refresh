# toeic_refresh

定時重新載入雲科大 TOEIC 線上模擬測驗頁面，避免閒置太久被登出。登入失效時會自動重新登入；自動登入失敗（例如頁面要求驗證碼）時，改為提醒你手動登入。

## 需求

- Windows（帳密存放在 Windows 認證管理員）
- Python 3.10 以上
- 已安裝 Google Chrome（程式直接使用系統上的 Chrome，不需另外下載 Playwright 瀏覽器）

## 安裝

```powershell
git clone https://github.com/ttdragon0722/toeic_refresh.git
cd toeic_refresh
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 使用方式

### 1. 儲存帳密（選用）

想讓程式自動登入，先儲存帳號密碼：

```powershell
python refresh.py --save-login
```

輸入的帳密會存進 Windows 認證管理員，不會寫進任何檔案。程式只會在 `yuntech.edu.tw` 的 HTTPS 頁面填入帳密。

不儲存也可以使用，需要登入時程式會請你在 Chrome 視窗手動登入。

### 2. 開始刷新

```powershell
python refresh.py
```

程式會開啟一個 Chrome 視窗，載入 TOEIC 頁面，之後每 20 分鐘重新載入一次。按 `Ctrl+C` 結束。

若畫面出現以下提示，代表需要你手動登入：

```
>>> 請在 Chrome 視窗完成登入，完成後回到這裡按 Enter：
```

在 Chrome 視窗登入後，回到終端機按 Enter 即可繼續。

### 常用參數

| 參數 | 說明 |
|------|------|
| `--minutes N` | 刷新間隔（分鐘），預設 20，範圍 0～1440 |
| `--url URL` | 要刷新的網址，預設為程式內建的 TOEIC 頁面 |
| `--save-login` | 儲存自動登入用的帳密 |
| `--delete-login` | 刪除已儲存的帳密 |

範例：

```powershell
# 測試用：每 1 分鐘刷新一次
python refresh.py --minutes 1

# 刷新其他頁面
python refresh.py --url "https://www.assessment.yuntech.edu.tw/..."
```

## 注意事項

- 瀏覽器資料（包含登入 cookie）存在專案內的 `chrome_profile/` 資料夾，已列入 `.gitignore`，請勿上傳或分享這個資料夾。
- 執行期間請不要關閉程式開啟的 Chrome 視窗，關閉後程式會結束。
- 要更換帳密，先執行 `--delete-login`，再執行 `--save-login`。
