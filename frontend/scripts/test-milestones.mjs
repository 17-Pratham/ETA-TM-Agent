import assert from 'node:assert/strict'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
import bundle from '../src/features/shipments/data/active-shipments.json' with { type: 'json' }

const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
try {
  const { default: JourneyMilestones } = await vite.ssrLoadModule('/src/features/shipments/JourneyMilestones.tsx')
  const { groupMilestones } = await vite.ssrLoadModule('/src/features/shipments/milestoneView.ts')
  const scenario = bundle.investigations['0002000001']
  const groups = groupMilestones(scenario.milestones, scenario.referenceTime)
  const customs = groups.filter(group => group.event.eventCode === 'CUSTOMS_CLEARED')
  assert.equal(customs.length, 1)
  assert.equal(customs[0].reports.length, 2)
  assert.deepEqual(customs[0].reports.map(report => report.recordKind).sort(), ['EM', 'scenario'])
  assert.deepEqual(groups.map(group => group.event.eventCode), ['DEPART_ORIGIN', 'ARRIVE_PORT', 'CUSTOMS_CLEARED', 'ARRIVED_DC'])
  assert.deepEqual(groups.map(group => group.state), ['completed', 'completed', 'completed', 'pending'])
  const html = renderToStaticMarkup(React.createElement(JourneyMilestones, { events: scenario.milestones, referenceTime: scenario.referenceTime }))
  assert.match(html, /milestone-node completed/)
  assert.match(html, /milestone-node pending/)
  assert.match(html, />Completed<\/span>/)
  assert.match(html, />Pending<\/span>/)
  assert.match(html, /Sources \(2\)/)
  assert.match(html, /POC_SYNTHETIC · EM/)
  assert.match(html, /POC_SYNTHETIC · scenario/)

  const base = { name: 'Event', location: 'A', eventCode: 'EVENT', locationId: 'A', actual: '2026-12-24T10:00:00Z', planned: '', estimated: '', status: 'REPORTED', source: 'X', updated: '', zone: 'UTC', order: 1 }
  assert.equal(groupMilestones([base, { ...base, actual: '2026-12-24T10:01:00Z' }]).length, 2)
  assert.equal(groupMilestones([base, { ...base, eventCode: 'OTHER' }]).length, 2)
  assert.equal(groupMilestones([base, { ...base, locationId: 'B' }]).length, 2)
  assert.equal(groupMilestones([base, { ...base, zone: 'destination local', actual: '2026-12-24T10:00:00' }]).length, 2)
  assert.equal(groupMilestones([base, { ...base, eventCode: undefined }]).length, 2)
  const pending = { ...base, actual: '', status: 'PLANNED', planned: '2026-12-25T10:00:00Z' }
  assert.equal(groupMilestones([pending, { ...pending, source: 'Y' }]).length, 1)
  assert.equal(groupMilestones([pending, { ...pending, planned: '2026-12-26T10:00:00Z' }]).length, 2)
  assert.equal(groupMilestones([{ ...pending, status: 'DELAYED' }])[0].state, 'delayed')
  assert.equal(groupMilestones([{ ...pending, status: '', planned: '', estimated: '' }])[0].state, 'unknown')
  for (const shipment of bundle.shipments) {
    const detail = bundle.investigations[shipment.id]
    const rows = groupMilestones(detail.milestones, detail.referenceTime)
    assert.equal(rows.reduce((n, row) => n + row.reports.length, 0), detail.milestones.length)
    assert.ok(rows.every(row => row.state !== 'completed' || row.event.actual))
    assert.ok(rows.every(row => row.state !== 'delayed' || row.event.status.toUpperCase() === 'DELAYED'))
    renderToStaticMarkup(React.createElement(JourneyMilestones, { events: detail.milestones, referenceTime: detail.referenceTime }))
  }
  console.log(`Milestone checks passed for ${bundle.shipments.length} shipments, including ordering, statuses, report grouping and source provenance.`)
} finally { await vite.close() }
