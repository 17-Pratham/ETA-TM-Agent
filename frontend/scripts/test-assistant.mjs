import assert from 'node:assert/strict'
import { createServer } from 'vite'
const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
const saved = globalThis.fetch
try {
  const { askShipmentAssistant } = await vite.ssrLoadModule('/src/features/shipments/assistantService.ts')
  let sent
  globalThis.fetch = async (url, options) => { sent = { url, body: JSON.parse(options.body) }; return new Response(JSON.stringify({ shipmentId: '0001001599', answer: 'Synthetic evidence' })) }
  const history = Array.from({ length: 8 }, (_, i) => ({ role: i % 2 ? 'assistant' : 'user', content: `Turn ${i}` }))
  assert.equal(await askShipmentAssistant('0001001599', 'Question', history), 'Synthetic evidence')
  assert.equal(sent.url, '/api/shipments/0001001599/assistant')
  assert.equal(sent.body.history.length, 6)
  assert.ok(sent.body.history.every(message => message.shipmentId === '0001001599'))
  globalThis.fetch = async () => new Response('', { status: 503 })
  await assert.rejects(askShipmentAssistant('0001001599', 'Question', []))
  globalThis.fetch = async () => new Response(JSON.stringify({ shipmentId: 'other', answer: 'Wrong shipment' }))
  await assert.rejects(askShipmentAssistant('0001001599', 'Question', []))
  globalThis.fetch = async () => { throw new Error('offline') }
  await assert.rejects(askShipmentAssistant('0001001599', 'Question', []))
  console.log('Assistant service checks passed: selected ID, bounded history, success and errors.')
} finally { globalThis.fetch = saved; await vite.close() }
