export type AssistantMessage = { role: 'user' | 'assistant'; content: string }

export async function askShipmentAssistant(id: string, question: string, prior: AssistantMessage[]): Promise<string> {
  const history = prior.slice(-6).map(message => ({ ...message, content: message.content.slice(0, 4000), shipmentId: id }))
  const response = await fetch(`/api/shipments/${encodeURIComponent(id)}/assistant`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: question, history }),
  })
  if (!response.ok) throw new Error('Assistant unavailable')
  const result: unknown = await response.json()
  if (!result || typeof result !== 'object' || !('shipmentId' in result) || result.shipmentId !== id || !('answer' in result) || typeof result.answer !== 'string' || !result.answer.trim()) throw new Error('Invalid assistant response')
  return result.answer
}
