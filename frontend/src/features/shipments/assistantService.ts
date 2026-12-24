export type AssistantMessage = { role: 'user' | 'assistant'; content: string }

async function requestAnswer(path: string, body: object, shipmentId?: string): Promise<string> {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) throw new Error('Assistant unavailable')
  const result: unknown = await response.json()
  if (!result || typeof result !== 'object' || !('answer' in result) || typeof result.answer !== 'string' || !result.answer.trim()) throw new Error('Invalid assistant response')
  if (shipmentId && (!('shipmentId' in result) || result.shipmentId !== shipmentId)) throw new Error('Invalid assistant response')
  return result.answer
}

export async function askShipmentAssistant(id: string, question: string, prior: AssistantMessage[]): Promise<string> {
  const history = prior.slice(-6).map(message => ({ ...message, content: message.content.slice(0, 4000), shipmentId: id }))
  return requestAnswer(`/api/shipments/${encodeURIComponent(id)}/assistant`, { message: question, history }, id)
}

export async function askGeneralAssistant(question: string, prior: AssistantMessage[]): Promise<string> {
  const history = prior.slice(-6).map(message => ({ ...message, content: message.content.slice(0, 4000) }))
  return requestAnswer('/api/assistant', { message: question, history })
}
