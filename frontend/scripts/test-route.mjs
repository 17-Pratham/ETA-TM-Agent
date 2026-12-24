import assert from 'node:assert/strict'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
import bundle from '../src/features/shipments/data/active-shipments.json' with { type: 'json' }
const records = bundle.investigations
const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
try {
  const { default: Route } = await vite.ssrLoadModule('/src/features/shipments/RouteIllustration.tsx')
  const markup = (legs, route) => renderToStaticMarkup(React.createElement(Route, { legs, route }))
  const multimodal = markup(records['0002000001'].legs, [])
  assert.match(multimodal, /ship-art/)
  assert.match(multimodal, /truck-art/)
  assert.match(multimodal, /Shanghai Port/)
  assert.match(multimodal, /Oakland Port/)
  const road = markup(records['0002000007'].legs, [])
  assert.match(road, /truck-art/)
  assert.doesNotMatch(road, /ship-art/)
  const noLegs = markup([], ['Origin', 'Destination'])
  assert.doesNotMatch(noLegs, /ship-art|truck-art/)
  assert.match(markup([], []), /Route information is not available/)
  const disconnected = markup([{ ...records['0002000001'].legs[0], to: 'Unmatched' }, records['0002000001'].legs[2]], ['Origin', 'Destination'])
  assert.doesNotMatch(disconnected, /ship-art|truck-art/)
  console.log('Route rendering checks passed: multimodal, road, missing and disconnected legs.')
} finally { await vite.close() }
