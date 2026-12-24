import type { EtaAssessment, PocAssessment } from './investigationData'

export type AssistantMessage = { role: 'user' | 'assistant'; content: string; evidenceText?: string }

export async function askShipmentAssistant(id: string, question: string, prior: AssistantMessage[]): Promise<{ answer: string; evidenceText?: string; assessments?: { etaAssessment: EtaAssessment; pocAssessment: PocAssessment } }> {
  const history = prior.slice(-6).map(message => ({ role: message.role, content: message.content.slice(0, 4000), shipmentId: id }))
  const response = await fetch(`/api/shipments/${encodeURIComponent(id)}/assistant`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: question, history }),
  })
  if (!response.ok) throw new Error('Assistant unavailable')
  const result: unknown = await response.json()
  if (!result || typeof result !== 'object' || !('shipmentId' in result) || result.shipmentId !== id || !('answer' in result) || typeof result.answer !== 'string' || !result.answer.trim()) throw new Error('Invalid assistant response')
  const evidence = 'evidence' in result && result.evidence && typeof result.evidence === 'object' ? result.evidence : null
  const assessments = evidence && 'etaAssessment' in evidence && 'pocAssessment' in evidence ? { etaAssessment: evidence.etaAssessment as EtaAssessment, pocAssessment: evidence.pocAssessment as PocAssessment } : undefined
  return { answer: result.answer, evidenceText: 'evidenceText' in result && typeof result.evidenceText === 'string' ? result.evidenceText : undefined, ...(assessments ? { assessments } : {}) }
}
