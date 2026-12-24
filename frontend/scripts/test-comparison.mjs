import assert from 'node:assert/strict'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
import bundle from '../src/features/shipments/data/active-shipments.json' with { type: 'json' }
const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
try {
  const { default: Page } = await vite.ssrLoadModule('/src/features/shipments/InvestigationPage.tsx')
  const render = (id) => renderToStaticMarkup(React.createElement(Page, { shipment: bundle.shipments.find(s => s.id === id), detail: bundle.investigations[id], onExplain: () => {} }))
  const scenario = render('0002000001')
  for (const value of ['Source ETA comparison', 'SAP ECC', 'SAP Event Management', 'Freight forwarder', 'JDA derived planning', 'Derived planning', 'dc arrival', 'UTC', 'SC01', 'Data freshness', 'Not checked', 'Recent (within 48 hours)', 'does not guarantee the arrival date']) assert.ok(scenario.includes(value), value)
  assert.ok(scenario.includes('Traffic and weather ETA assessment'))
  assert.ok(scenario.includes('Illustrative road-leg POC estimate'))
  assert.ok(scenario.includes('Investigate and explain with assistant'))
  const { default: List } = await vite.ssrLoadModule('/src/features/shipments/ShipmentList.tsx')
  const list = renderToStaticMarkup(React.createElement(List, { shipments: bundle.shipments, onSelect: () => {} }))
  assert.doesNotMatch(list, /Reported destination ETA|Source ETA comparison/)
  const legacyDetail = structuredClone(bundle.investigations['0001001599'])
  legacyDetail.sourceEtas = legacyDetail.sourceEtas.map(row => row.source === 'ECC' ? { ...row, value: '2026-12-25', zone: 'date only', received: '' } : { ...row, value: '' })
  const legacy = renderToStaticMarkup(React.createElement(Page, { shipment: bundle.shipments.find(s => s.id === '0001001599'), detail: legacyDetail }))
  assert.ok(legacy.includes('date only'))
  assert.ok(legacy.includes('Not available'))
  const recommendation = { status: 'Unable to recommend', method: 'Rule-based', ruleVersion: 'test', arrival: null, scope: 'DC_ARRIVAL', destination: 'Test', referenceTime: null, reasons: ['No recent source data'], warnings: ['Stale update'], sourcesUsed: [], plannedReference: null, confirmedMilestone: null }
  const unavailable = renderToStaticMarkup(React.createElement(Page, { shipment: bundle.shipments[0], detail: bundle.investigations[bundle.shipments[0].id], recommendation }))
  for (const value of ['Preliminary ETA recommendation', 'Rule-based', 'Unable to recommend', 'No recent source data', 'Stale update']) assert.ok(unavailable.includes(value), value)
  console.log('Comparison and recommendation rendering checks passed.')
} finally { await vite.close() }
