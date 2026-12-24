import assert from 'node:assert/strict'
import { createServer } from 'vite'
const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
const saved = globalThis.fetch
try {
  const { askShipmentAssistant } = await vite.ssrLoadModule('/src/features/shipments/assistantService.ts')
  let sent
  globalThis.fetch = async (url, options) => { sent = { url, body: JSON.parse(options.body) }; return new Response(JSON.stringify({ shipmentId: '0001001599', answer: 'Synthetic answer', evidenceText: 'Provider evidence' })) }
  const history = Array.from({ length: 8 }, (_, i) => ({ role: i % 2 ? 'assistant' : 'user', content: `Turn ${i}`, evidenceText: 'Do not resend' }))
  assert.deepEqual(await askShipmentAssistant('0001001599', 'Question', history), { answer: 'Synthetic answer', evidenceText: 'Provider evidence' })
  assert.equal(sent.url, '/api/shipments/0001001599/assistant')
  assert.equal(sent.body.history.length, 6)
  assert.ok(sent.body.history.every(message => message.shipmentId === '0001001599'))
  assert.ok(sent.body.history.every(message => !('evidenceText' in message)))
  globalThis.fetch = async () => new Response(JSON.stringify({ shipmentId: '0002000001', answer: 'Second shipment', evidenceText: 'Separate evidence' }))
  assert.deepEqual(await askShipmentAssistant('0002000001', 'Question', []), { answer: 'Second shipment', evidenceText: 'Separate evidence' })
  globalThis.fetch = async () => new Response(JSON.stringify({ shipmentId: '0002000001', answer: 'Updated', evidence: { etaAssessment: { status: 'Calculated' }, pocAssessment: { status: 'Calculated' } } }))
  const updated = await askShipmentAssistant('0002000001', 'Investigate', [])
  assert.equal(updated.assessments.pocAssessment.status, 'Calculated')
  globalThis.fetch = async () => new Response('', { status: 503 })
  await assert.rejects(askShipmentAssistant('0001001599', 'Question', []))
  globalThis.fetch = async () => new Response(JSON.stringify({ shipmentId: 'other', answer: 'Wrong shipment' }))
  await assert.rejects(askShipmentAssistant('0001001599', 'Question', []))
  globalThis.fetch = async () => { throw new Error('offline') }
  await assert.rejects(askShipmentAssistant('0001001599', 'Question', []))
  console.log('Assistant service checks passed: selected ID, bounded history, success and errors.')
} finally { globalThis.fetch = saved; await vite.close() }
