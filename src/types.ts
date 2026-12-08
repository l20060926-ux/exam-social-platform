export type Subject = '歷史' | '地理' | '公民'
export type Question = {
  id: string; year: number; subject: Subject | null; originalNumber: number
  type: 'choice' | 'constructed'; prompt: string
  options: { label: string; text: string }[]; officialAnswer: string | null
  referenceAnswer: string | null; scoringStandard: string | null
  sourcePage: number | null; answerPdfPage: number | null
  sourcePdf: string; scoringPdf: string | null; materialSource: string; reviewStatus: string
  classificationStatus?: '已確認' | '待確認'; classificationReason?: string
}
export type Attempt = { questionId: string; answer: string; correct: boolean | null; timestamp: number; kind: 'choice' | 'self-check'; mastered?: boolean }

