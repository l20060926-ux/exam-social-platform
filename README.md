Warning: fs was declared with const; use let for reassignable variables.
# 社會Cram School

給高中學生使用的學測社會科歷屆試題練習網站。介面採繁體中文（台灣），題庫依使用者提供的 111～115 年 PDF 建立，答題紀錄與收藏只存在瀏覽器 LocalStorage。

## 功能

- 首頁提供歷史、地理、公民入口、歷屆試題、錯題本與學習統計。
- 可依年度、科目、題型篩選，並依原試卷題號練習。
- 選擇題以官方答案自動批改；答錯題目會加入錯題本。
- 非選擇題提供作答欄及官方評分 PDF 參考，不會由系統自動判分。
- 題目附原始 PDF 頁面連結，以保留地圖、統計圖表及原始版面。
- Recharts 科目統計只採真實練習紀錄；尚無可用資料時顯示空白提示。

## 本機安裝與開發

需要 Node.js 及 npm。

```sh
npm install
npm run dev
```

## 建置與預覽

```sh
npm run build
npm run preview
```

正式檔案輸出至 `dist/`。題庫擷取腳本使用 Python 3 與 `pypdf`；在已安裝該套件的環境可執行 `python scripts/build_question_bank.py --check` 檢查並更新題庫完整性報告。資料來源 PDF 放在 `public/sources/`，JSON 題庫位於 `src/data/questions.json`。

## 題庫完整性與待確認事項

資料盤點結果請見 [`data-integrity-report.md`](data-integrity-report.md)。目前共整理 326 題：111 年 67 題、112 年 66 題、113 年 64 題、114 年 64 題、115 年 65 題。答案與題目均可追溯至保留的原始 PDF。

提供的選擇題卷為歷史、地理、公民合卷，官方答案檔未標示每題所屬科目；因此選擇題均暫列「科目待確認」，不以題目內容猜測分類。113 年第 35 題與第 62 題選項文字抽取不完整，已從學生練習清單隱藏，原始 JSON 與報告仍保留供人工覆核。非選擇題參考答案及評分原則以官方 PDF 原件供學生核對，未以未確認的抽取文字取代。

## Render Static Site 部署

專案含 [`render.yaml`](render.yaml)，建立 Render Static Site 時可連結 GitHub 儲存庫並使用設定檔：

- 建置命令：`npm install && npm run build`
- 發布目錄：`dist`
- SPA fallback：所有路徑 rewrite 至 `/index.html`，支援重新整理子頁面。

## GitHub

將專案資料夾加入 Git 儲存庫後即可提交與更新。不要提交密碼、存取 Token、`.env` 或個人機密；`.gitignore` 已排除常見環境檔與建置輸出。原始題目 PDF 會隨專案保留於 `public/sources/`。
