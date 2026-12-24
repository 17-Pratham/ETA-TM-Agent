import assert from 'node:assert/strict'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
const vite = await createServer({ configFile: false, server: { middlewareMode: true, watch: null }, appType: 'custom' })
try {
  const { AssistantText, AssistantEvidence } = await vite.ssrLoadModule('/src/features/shipments/AssistantPanel.tsx')
  const html = renderToStaticMarkup(React.createElement(AssistantText, { content: '### Evidence\n\n**Important**\n\n- One\n- Two\n\n<script>alert(1)</script>\n\n[Bad](javascript:alert%281%29) [Good](https://example.com) ![image](https://example.com/track)' }))
  assert.match(html, /<h3>Evidence<\/h3>/)
  assert.match(html, /<strong>Important<\/strong>/)
  assert.match(html, /<li>One<\/li>/)
  assert.doesNotMatch(html, /<script|<img|javascript:/i)
  assert.match(html, /rel="noopener noreferrer"/)
  const evidence = renderToStaticMarkup(React.createElement(AssistantEvidence, { content: 'Provider: TomTom\n\n<script>unsafe</script>' }))
  assert.match(evidence, /<details class="assistant-evidence"><summary>View evidence<\/summary>/)
  assert.doesNotMatch(evidence, /<details[^>]* open|<script/i)
  assert.match(evidence, /Provider: TomTom/)
  console.log('Markdown checks passed: headings, emphasis, lists and unsafe HTML/links.')
} finally { await vite.close() }
