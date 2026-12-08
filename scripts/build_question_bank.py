"""Extract a reviewable GSAT social-science question inventory from supplied PDFs.

Text is never invented: every stem and answer is traceable to a preserved source PDF.
Items whose subject or constructed-response text could not be safely mapped remain flagged.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "public" / "sources"
OUT = ROOT / "src" / "data" / "questions.json"
REPORT = ROOT / "data-integrity-report.md"
YEARS = range(111, 116)
SUBJECTS = ("歷史", "地理", "公民")


def extract_pdf(path: Path) -> tuple[list[str], int]:
    reader = PdfReader(str(path))
    return [page.extract_text() or "" for page in reader.pages], len(reader.pages)


def question_pdf(year: int) -> Path | None:
    files = list((SOURCE_ROOT / str(year)).glob("*.pdf"))
    return next((p for p in files if "試卷" in p.name or "試題" in p.name), None)


def parse_keys(year: int) -> dict[int, str]:
    files = list((SOURCE_ROOT / str(year)).glob("*答案.pdf"))
    # The answer key is a one-page PDF; constructed-response grading PDFs have a different name.
    answer = next((p for p in files if "參考答案" not in p.name and "評分原則" not in p.name and "評分標準" not in p.name), None)
    if not answer:
        return {}
    pages, _ = extract_pdf(answer)
    text = " ".join(pages)
    pairs = re.findall(r"(?<!\d)(\d{1,2})\s*([A-D／/])(?=\s|$)", text)
    return {int(n): ("/" if ans in "／/" else ans) for n, ans in pairs}


def scoring_file(year: int) -> Path | None:
    return next((p for p in (SOURCE_ROOT / str(year)).glob("*.pdf") if "評分原則" in p.name or "評分標準" in p.name), None)


def open_question_map(path: Path | None) -> tuple[dict[int, dict[str, object]], list[str]]:
    if not path:
        return {}, ["找不到非選擇題官方評分原則 PDF"]
    pages, _ = extract_pdf(path)
    all_text = "\n".join(pages)
    found: dict[int, dict[str, object]] = {}
    # Official introduction explicitly groups the question numbers by subject. Only use those mappings.
    intro = "".join(unicodedata.normalize("NFKC", all_text[: min(len(all_text), 5000)]).split())
    # The official introduction enumerates each subject's constructed-response question numbers.
    for match in re.finditer(r"(公民與社會|公民|歷史|地理)科的第([\d、,，和與]+)題", intro):
        subj = "公民" if match.group(1).startswith("公民") else match.group(1)
        for n in re.findall(r"\d+", match.group(2)):
            found[int(n)] = {"subject": subj, "answerPage": None}
    for number in found:
        for page_no, text in enumerate(pages, start=1):
            if re.search(rf"第\s*{number}\s*題", text):
                found[number]["answerPage"] = page_no
                break
    return found, []


def parse_questions(pages: list[str], keys: dict[int, str]) -> tuple[list[dict[str, object]], list[str]]:
    full = "\n".join(pages)
    # Prefer literal question starts such as "1."; final parsed records are validated against the answer key.
    starts = list(re.finditer(r"(?m)(?:^|\n)\s*(\d{1,2})\s*\.\s*", full))
    anchors: list[re.Match[str]] = []
    expected = 1
    for match in starts:
        n = int(match.group(1))
        if n == expected and n in keys:
            anchors.append(match)
            expected += 1
    warnings: list[str] = []
    if not anchors:
        return [], ["無法依官方答案題號抽出題目，需人工檢查版面"]
    records = []
    for i, anchor in enumerate(anchors):
        number = int(anchor.group(1))
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(full)
        prompt = " ".join(full[anchor.end():end].split()).strip()
        # Remove trailing page furniture that can follow the last question.
        prompt = re.sub(r"\s+\d{3}年學測.*$", "", prompt)
        if not prompt:
            warnings.append(f"第 {number} 題抽取文字為空")
        page = None
        offset = 0
        for idx, text in enumerate(pages, start=1):
            if offset <= anchor.start() < offset + len(text):
                page = idx
                break
            offset += len(text) + 1
        answer = keys[number]
        question_type = "constructed" if answer == "/" else "choice"
        option_matches = list(re.finditer(r"\(([A-D])\)", prompt))
        options = []
        for j, opt in enumerate(option_matches):
            stop = option_matches[j + 1].start() if j + 1 < len(option_matches) else len(prompt)
            options.append({"label": opt.group(1), "text": prompt[opt.end():stop].strip()})
        stem = prompt[:option_matches[0].start()].strip() if question_type == "choice" and option_matches else prompt
        records.append({
            "id": f"gsat-{number}-{number}",  # Year is added by caller.
            "year": None,
            "subject": None,
            "originalNumber": number,
            "type": question_type,
            "prompt": stem,
            "options": options if question_type == "choice" else [],
            "officialAnswer": answer if question_type == "choice" else None,
            "referenceAnswer": None,
            "scoringStandard": None,
            "sourcePage": page,
            "materialSource": "原始官方試卷 PDF（保留圖表、地圖及版面）",
            "reviewStatus": "needs_subject_review" if question_type == "choice" else "needs_text_review",
            "media": {"kind": "official-pdf-page", "page": page},
        })
        if question_type == "choice" and len(options) != 4:
            warnings.append(f"第 {number} 題選項抽取 {len(options)} 個，應人工核對原始 PDF")
    return records, warnings


def run(check_only: bool = False) -> int:
    all_items: list[dict[str, object]] = []
    report_lines = ["# 題庫資料完整性檢查報告", "", "資料來源：使用者提供的五年學測社會 ZIP。所有原始 PDF 均保存在 `public/sources/`。", "", "> PDF 文字層可抽取；原始 PDF 作為圖表、地圖及版面權威來源。選擇題的科目分類與非選擇題答案文字未臆測，未確認項目於題庫標記待人工確認。", "", "## 年度檔案與題目盤點", "", "| 年度 | 試卷頁數/文字 | 官方答案 | 非選題評分原則 | 抽取題數 | 選擇題 | 非選題 | 科目已確認 | 異常 |", "|---:|---|---|---|---:|---:|---:|---:|---|"]
    global_errors: list[str] = []
    for year in YEARS:
        folder = SOURCE_ROOT / str(year)
        pdfs = list(folder.glob("*.pdf"))
        main = question_pdf(year)
        key = parse_keys(year)
        scoring = scoring_file(year)
        year_errors: list[str] = []
        if not folder.exists() or len(pdfs) == 0:
            year_errors.append("缺少年度檔案")
        if not main:
            year_errors.append("缺少試卷 PDF")
            pages = []
        else:
            pages, page_count = extract_pdf(main)
            chars = sum(map(len, pages))
            if chars < 1000:
                year_errors.append("試卷文字層不足，需 OCR / 人工核對")
        if not key:
            year_errors.append("無法抽取官方選擇題答案")
        if not scoring:
            year_errors.append("缺少非選題評分原則 PDF")
        review_map, map_errors = open_question_map(scoring)
        year_errors.extend(map_errors)
        items, parse_warnings = parse_questions(pages, key) if pages else ([], [])
        year_errors.extend(parse_warnings)
        for item in items:
            item["id"] = f"gsat-{year}-{item['originalNumber']}"
            item["year"] = year
            item["sourcePdf"] = "/sources/" + str(year) + "/" + main.name
            item["scoringPdf"] = "/sources/" + str(year) + "/" + scoring.name if scoring else None
            number = int(item["originalNumber"])
            if item["type"] == "constructed" and number in review_map:
                item["subject"] = review_map[number]["subject"]
                item["answerPdfPage"] = review_map[number]["answerPage"]
                item["reviewStatus"] = "needs_reference_text_review"
            elif item["type"] == "constructed":
                item["reviewStatus"] = "needs_subject_and_reference_review"
                year_errors.append(f"非選題 {number} 未能從評分原則前言確認科目")
            else:
                item["answerPdfPage"] = None
                if len(item["options"]) != 4:
                    item["reviewStatus"] = "needs_option_and_subject_review"
            if item["sourcePage"] is None:
                year_errors.append(f"第 {number} 題缺少原始 PDF 頁碼對應")
        all_items.extend(items)
        choice_n = sum(x["type"] == "choice" for x in items)
        open_n = sum(x["type"] == "constructed" for x in items)
        subject_n = sum(x["subject"] in SUBJECTS for x in items)
        if not any("題抽取" in e for e in year_errors):
            if len(items) != len(key):
                year_errors.append(f"答案鍵 {len(key)} 題、題目抽取 {len(items)} 題，數量不一致")
        if len({x["id"] for x in items}) != len(items):
            year_errors.append("發現重複題目 ID")
        report_lines.append(f"| {year} | {page_count if main else 0} 頁 / {chars if main else 0} 字 | {'有' if key else '缺'}（{len(key)} 題） | {'有' if scoring else '缺'} | {len(items)} | {choice_n} | {open_n} | {subject_n}/{len(items)} | {'；'.join(dict.fromkeys(year_errors)) or '無結構性異常；分類/答案文字待覆核'} |")
        global_errors.extend(f"{year}：{e}" for e in year_errors)
    ids = [x["id"] for x in all_items]
    if len(ids) != len(set(ids)):
        global_errors.append("全庫存在重複 ID")
    unresolved = Counter(x["reviewStatus"] for x in all_items)
    report_lines += ["", "## 各年度、科目與題型覆蓋", "", "目前試卷與答案是「社會考科整科合卷」，原 ZIP 沒有依歷史、地理、公民分開的選擇題答案或題冊。官方非選題評分原則可確認非選題科目；選擇題科目尚未在官方資料中以機器可驗證方式逐題對應，因此不自行猜科目。", "", "| 年度 | 科目 | 選擇題已確認 | 非選題已確認 | 待確認選擇題 |", "|---:|---|---:|---:|---:|"]
    for year in YEARS:
        year_items = [x for x in all_items if x["year"] == year]
        for subject in SUBJECTS:
            known = [x for x in year_items if x["subject"] == subject]
            report_lines.append(f"| {year} | {subject} | {sum(x['type'] == 'choice' for x in known)} | {sum(x['type'] == 'constructed' for x in known)} | {sum(x['type'] == 'choice' and x['subject'] is None for x in year_items)} |")
    report_lines += ["", "| 科目 | 已確認題目 | 待確認選擇題 |", "|---|---:|---:|"]
    for subject in SUBJECTS:
        confirmed = sum(x["subject"] == subject for x in all_items)
        report_lines.append(f"| {subject} | {confirmed} | {sum(x['type'] == 'choice' and x['subject'] is None for x in all_items)} |")
    report_lines += ["", "## 待人工確認與限制", "", "- 選擇題題目文字及選項依 PDF 文字層擷取；每題都附原始年度試卷頁碼，圖表/地圖以原 PDF 頁面保留，不用遺失圖像的純文字取代原件。", "- 選擇題答案依官方答案 PDF 題號對應；題數/選項結構異常會列於年度異常欄。", "- 113 年第 35 題及第 62 題選項抽取不完整，原始 JSON 保留供人工覆核；網站練習清單已隱藏這兩題，確認前不會提供給學生作答或統計。", "- 非選題科目與評分 PDF 頁碼依官方評分原則前言/題號對應；答案內容暫以原始評分原則 PDF 頁面作為權威來源，尚未將文字擅自改寫或拆解。", "- 每題均可依原 PDF 頁面人工覆核；未確認的題目不會以猜測的科目、答案或解析標成正式資料。", "", "## 原始 PDF 檔案", ""]
    for year in YEARS:
        files = sorted((SOURCE_ROOT / str(year)).glob("*.pdf"))
        report_lines += [f"### {year} 年", ""] + [f"- `{p.name}` ({p.stat().st_size:,} bytes)" for p in files] + [""]
    if not check_only:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({"schemaVersion": 1, "source": "使用者提供之官方學測社會科 PDF；未補入外部題目", "items": all_items}, ensure_ascii=False, indent=2), encoding="utf-8")
        REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"題目：{len(all_items)}；reviewStatus：{dict(unresolved)}")
    print(f"完整性報告：{REPORT.relative_to(ROOT)}")
    for error in global_errors:
        print(f"異常：{error}")
    return 1 if any("重複" in x or "數量不一致" in x for x in global_errors) else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="只檢查，不重寫 JSON / 報告")
    args = parser.parse_args()
    raise SystemExit(run(args.check))
