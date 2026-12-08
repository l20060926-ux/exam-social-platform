import raw from './data/questions.json'
import classificationRaw from './data/subject-classification.json'
import type { Attempt, Question, Subject } from './types'

// 選項抽取尚未完整確認的兩題保留於原始 JSON/報告，但不提供給學生練習。
type ClassificationRecord = { id: string; subject: Subject | null; status: '已確認' | '待確認'; reason: string }
const classificationById = new Map((classificationRaw as { items: ClassificationRecord[] }).items.map(item => [item.id, item]))
export const questions = (raw as { items: Question[] }).items
  .filter(q => q.reviewStatus !== 'needs_option_and_subject_review')
  .map(q => {
    const classification = classificationById.get(q.id)
    return {
      ...q,
      subject: (classification?.subject ?? q.subject) as Subject | null,
      classificationStatus: classification?.status ?? (q.subject ? '已確認' : '待確認'),
      classificationReason: classification?.reason ?? '目前沒有足夠資料確認主要科目。',
    }
  })
export const subjects = ['歷史', '地理', '公民'] as const
const ATTEMPTS = 'gsat-social-attempts-v1'
const FAVORITES = 'gsat-social-favorites-v1'
const WRONGS = 'gsat-social-wrongs-v1'
const ANSWERS = 'gsat-social-answers-v1'

function read<T>(key: string, fallback: T): T {
  try { const value = localStorage.getItem(key); return value ? JSON.parse(value) as T : fallback } catch { return fallback }
}
function write<T>(key: string, value: T) { localStorage.setItem(key, JSON.stringify(value)); window.dispatchEvent(new Event('study-change')) }
export const getAttempts = () => read<Attempt[]>(ATTEMPTS, [])
export const getFavorites = () => read<string[]>(FAVORITES, [])
export const getWrongs = () => read<string[]>(WRONGS, [])
export const getAnswers = () => read<Record<string, string>>(ANSWERS, {})
export function saveAnswer(id: string, answer: string) { const a = getAnswers(); a[id] = answer; write(ANSWERS, a) }
export function toggleFavorite(id: string) { const s = new Set(getFavorites()); s.has(id) ? s.delete(id) : s.add(id); write(FAVORITES, [...s]) }
export function removeWrong(id: string) { write(WRONGS, getWrongs().filter(x => x !== id)) }
export function submitChoice(q: Question, answer: string) {
  const correct = answer === q.officialAnswer
  const records = getAttempts(); records.push({ questionId: q.id, answer, correct, timestamp: Date.now(), kind: 'choice' }); write(ATTEMPTS, records)
  const wrongs = new Set(getWrongs()); if (!correct) wrongs.add(q.id); write(WRONGS, [...wrongs])
  return correct
}
export function submitSelfCheck(q: Question, answer: string, mastered: boolean) {
  const records = getAttempts(); records.push({ questionId: q.id, answer, correct: null, timestamp: Date.now(), kind: 'self-check', mastered }); write(ATTEMPTS, records)
  saveAnswer(q.id, answer)
}

