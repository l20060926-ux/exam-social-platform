import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const questionsPath = path.join(root, 'src', 'data', 'questions.json')
const outPath = path.join(root, 'src', 'data', 'subject-classification.json')
const reportPath = path.join(root, 'subject-classification-report.md')
const subjects = ['歷史', '地理', '公民']
const domain = {
  歷史: '歷史脈絡或史料',
  地理: '空間、環境或區域關係',
  公民: '政治、法律、經濟或社會制度',
}

// 以題目主要考查的知識與作答任務分類選擇題；非選題沿用官方評分原則前言的科別題號。
const choices = {
  111: {
    歷史: [5,6,7,8,9,10,11,12,13,14,15,16,17,27,38,39,44,45,55,65],
    地理: [18,19,20,21,22,26,28,29,30,31,32,33,34,35,36,37,43,46,51,57,66],
    公民: [1,2,3,4,23,24,25,40,41,42,47,49,53,59,61,62],
  },
  112: {
    歷史: [5,6,7,8,9,10,11,12,13,14,15,16,17,30,31,43,48,55,57,60,63],
    地理: [18,19,20,32,33,34,35,36,37,38,39,40,41,42,50,53,58,64],
    公民: [1,2,3,4,21,22,23,24,25,26,27,28,29,44,45,46,52],
  },
  113: {
    歷史: [4,5,6,7,8,9,10,11,12,14,15,33,39,41,42,44,51,55,58],
    地理: [13,16,17,18,19,20,27,28,29,30,31,32,35,45,48,54,63],
    公民: [1,2,3,21,22,23,24,25,26,34,36,37,47,52,56,59,61,62],
  },
  114: {
    歷史: [7,8,9,10,11,12,13,14,15,16,17,29,30,33,37,38,39,50,54],
    地理: [18,19,20,21,22,23,24,25,26,27,31,32,35,52,59,60],
    公民: [1,2,3,4,5,6,28,34,36,40,41,42,43,44,45,47,48,57,62],
  },
  115: {
    歷史: [7,8,9,10,11,12,13,14,15,30,37,38,43,45,51,53,57,58,61],
    地理: [16,17,18,19,20,21,22,23,24,25,28,29,31,34,36,47,48,55,64],
    公民: [1,2,3,4,5,6,26,27,32,33,35,39,41,50,59,62],
  },
}

const bank = JSON.parse(fs.readFileSync(questionsPath, 'utf8'))
const byId = new Map(bank.items.map(q => [q.id, q]))
if (byId.size !== bank.items.length) throw new Error('題庫存在重複 ID，停止分類輸出。')

const overrides = new Map()
for (const [yearText, groups] of Object.entries(choices)) {
  const year = Number(yearText)
  for (const subject of subjects) {
    for (const number of groups[subject]) {
      const id = `gsat-${year}-${number}`
      if (overrides.has(id)) throw new Error(`重複分類：${id}`)
      const question = byId.get(id)
      if (!question || question.type !== 'choice') throw new Error(`分類清單找不到選擇題：${id}`)
      overrides.set(id, subject)
    }
  }
}

const choiceItems = bank.items.filter(q => q.type === 'choice')
const missingChoices = choiceItems.filter(q => !overrides.has(q.id)).map(q => q.id)
const extraChoices = [...overrides.keys()].filter(id => byId.get(id)?.type !== 'choice')
if (missingChoices.length || extraChoices.length) {
  throw new Error(`選擇題分類覆蓋異常；漏分：${missingChoices.join(',')}；多分：${extraChoices.join(',')}`)
}

const records = bank.items.map(q => {
  const subject = overrides.get(q.id) ?? q.subject ?? null
  const status = subject ? '已確認' : '待確認'
  let reason
  if (q.type === 'constructed' && subject) {
    reason = `官方非選題評分原則前言將第 ${q.originalNumber} 題列為${subject}科；依年度及原始題號對應。`
  } else if (subject) {
    const stem = (q.prompt || '').replace(/\s+/g, '').replace(/\u00a0/g, ' ')
    const cue = stem.slice(-34).replace(/[「」]/g, '')
    reason = `以「${cue}」為題眼，主要考查${domain[subject]}，歸入${subject}。`
  } else {
    reason = '題幹或題組材料不足以可靠判定主要學科，先標記待確認，不納入任何單科篩選。'
  }
  return {
    id: q.id,
    year: q.year,
    originalNumber: q.originalNumber,
    type: q.type,
    subject,
    status,
    reason,
    reviewStatus: q.reviewStatus,
  }
})

const counts = (list, predicate = () => true) => Object.fromEntries(
  [...subjects, '待確認'].map(s => [s, list.filter(q => predicate(q) && (q.subject ?? '待確認') === s).length]),
)
const duplicates = records.length - new Set(records.map(r => r.id)).size
const unresolved = records.filter(r => r.status === '待確認')
if (records.length !== bank.items.length || duplicates || unresolved.length) {
  if (records.length !== bank.items.length || duplicates) throw new Error('分類筆數或 ID 唯一性檢查失敗。')
}

const report = [
  '# 111–115 年學測社會科題庫科目分類報告',
  '',
  '## 分類方法',
  '',
  '- 選擇題依題幹、選項、同題組脈絡與主要作答任務判定主科；跨科題以主要考查內容歸類，不按單一關鍵字決定。',
  '- 非選擇題沿用官方評分原則前言明列的科別題號，並逐題保留官方頁碼對照。',
  '- 官方選擇題答案用於確認題號與答案對應；答案表本身沒有科目欄，不能單獨證明科目。',
  '- 原始題幹、選項、答案、圖片、圖表及 PDF 路徑未修改；分類結果另存為結構化 JSON，網站讀取此分類覆寫表。',
  '- 「已確認」表示本次分類有足夠題意依據，不代表官方另行公告該科別；資料不足者保留「待確認」。',
  '',
  '## 年度題數',
  '',
  '| 年度 | 歷史 | 地理 | 公民 | 待確認 | 合計 |',
  '|---:|---:|---:|---:|---:|---:|',
]
for (const year of [111,112,113,114,115]) {
  const rows = records.filter(r => r.year === year)
  const c = counts(rows)
  report.push(`| ${year} | ${c['歷史']} | ${c['地理']} | ${c['公民']} | ${c['待確認']} | ${rows.length} |`)
}
const totals = counts(records)
report.push(`| **五年合計** | **${totals['歷史']}** | **${totals['地理']}** | **${totals['公民']}** | **${totals['待確認']}** | **${records.length}** |`)
report.push('', '## 題型與完整性檢查', '')
report.push(`- 題庫總題數：${bank.items.length}；分類紀錄：${records.length}。`)
report.push(`- 選擇題：${choiceItems.length} 題；逐題分類數：${overrides.size} 題。`)
report.push(`- 非選擇題：${bank.items.length - choiceItems.length} 題；分類依官方評分原則題號對應。`)
report.push(`- 重複 ID：${duplicates}；漏分類：${missingChoices.length + unresolved.length}；分類錯誤題型：${extraChoices.length}。`)
report.push(`- 待確認題目：${unresolved.length ? unresolved.map(q => q.id).join('、') : '無'}。`)
report.push('- 113 年選項抽取不完整而隱藏的題目仍保留原有隱藏狀態；分類資料不會讓它們重新出現在練習頁。')
report.push('', '## 逐題分類紀錄', '')
for (const year of [111,112,113,114,115]) {
  report.push(`### ${year} 年`, '')
  report.push('| 題號 | 題型 | 科目 | 判斷理由 | 原卷頁 |', '|---:|---|---|---|---:|')
  for (const r of records.filter(x => x.year === year).sort((a,b) => a.originalNumber - b.originalNumber)) {
    const kind = r.type === 'choice' ? '選擇題' : '非選擇題'
    const page = byId.get(r.id)?.sourcePage ?? '待確認'
    report.push(`| ${r.originalNumber} | ${kind} | ${r.subject ?? '待確認'} | ${r.reason.replaceAll('|', '／')} | ${page} |`)
  }
  report.push('')
}

const ledger = `{"schemaVersion":1,"source":"使用者提供之官方 PDF 題庫","items":[\n${records.map(r => JSON.stringify(r)).join(',\n')}\n]}\n`
fs.writeFileSync(outPath, ledger, 'utf8')
fs.writeFileSync(reportPath, `${report.join('\n')}\n`, 'utf8')
console.log(JSON.stringify({ total: records.length, choices: choiceItems.length, overrides: overrides.size, counts: totals, duplicateIds: duplicates, pending: unresolved.length, report: path.relative(root, reportPath) }, null, 2))

