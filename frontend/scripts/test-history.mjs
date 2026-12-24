import assert from 'node:assert/strict'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
try {
  const { default: HistoricalEvidence } = await vite.ssrLoadModule('/src/features/shipments/HistoricalEvidence.tsx')
  const history = { status: 'available', dataType: 'synthetic historical data', asOf: '2026-12-24T00:00:00Z', sampleSize: 5, minimumSample: 5, excluded: { 'ambiguous or missing join': 2 }, matching: { origin: 'Origin', destination: 'DC', mode: 'ROAD', carrier: null }, metrics: { medianTransitCalendarDays: 3, lateCount: 2, latePercent: 40, medianLateCalendarDays: 1 }, limitations: ['Calendar-day data only.'] }
  const html = renderToStaticMarkup(React.createElement(HistoricalEvidence, { history }))
  for (const value of ['Synthetic historical shipments', '5 comparable completed shipments', '40%', 'ambiguous or missing join: 2', 'not an ETA prediction']) assert.ok(html.includes(value), value)
  const missing = renderToStaticMarkup(React.createElement(HistoricalEvidence, { history: { ...history, status: 'insufficient comparable history', sampleSize: 2, metrics: null, reason: 'Too few records.' } }))
  assert.match(missing, /Insufficient comparable history/)
  assert.match(missing, /2 eligible; minimum 5/)
  assert.doesNotMatch(missing, /Median transit/)
  console.log('Historical evidence rendering checks passed.')
} finally { await vite.close() }
