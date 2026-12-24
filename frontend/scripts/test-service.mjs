import assert from 'node:assert/strict'
import { createServer } from 'vite'
const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
const originalFetch = globalThis.fetch
try {
  const { fetchShipments, fetchShipment, ShipmentNotFound } = await vite.ssrLoadModule('/src/features/shipments/shipmentService.ts')
  const controller = new AbortController()
  let requested
  globalThis.fetch = async (url, options) => {
    requested = { url, options }
    return new Response(JSON.stringify({ shipment: { id: '0002000001' }, investigation: {} }), { status: 200 })
  }
  const result = await fetchShipment('0002000001', controller.signal)
  assert.equal(requested.url, '/api/shipments/0002000001')
  assert.equal(requested.options.signal, controller.signal)
  assert.equal(result.shipment.id, '0002000001')
  await fetchShipment('a/b', controller.signal)
  assert.equal(requested.url, '/api/shipments/a%2Fb')
  globalThis.fetch = async () => new Response('', { status: 404 })
  await assert.rejects(fetchShipment('missing', controller.signal), ShipmentNotFound)
  globalThis.fetch = async () => new Response('', { status: 503 })
  await assert.rejects(fetchShipments(controller.signal))
  globalThis.fetch = async () => { throw new Error('offline') }
  await assert.rejects(fetchShipments(controller.signal))
  console.log('Shipment service checks passed: IDs, encoding, not found, backend error and offline.')
} finally {
  globalThis.fetch = originalFetch
  await vite.close()
}
