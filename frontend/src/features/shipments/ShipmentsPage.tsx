import { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import sbdLogo from '../../assets/branding/sbd-logo.png'
import yashLogo from '../../assets/branding/yash-technologies-supplied.png'
import { displayMode } from './mockShipments'
import { fetchShipments, fetchShipment, ShipmentNotFound } from './shipmentService'
import type { Shipment } from './types'
import type { Investigation, Recommendation, EtaAssessment, PocAssessment } from './investigationData'
import ShipmentList from './ShipmentList'
import InvestigationPage from './InvestigationPage'
import AssistantPanel from './AssistantPanel'
import Icon from './Icon'
import './shipments.css'

const categories = ['On track', 'Delayed', 'Not assessed'] as const
const pageSize = 10
const modeColorPalette: Record<string, string> = {
  Ocean: '#9b7bff',
  Air: '#ff72bc',
  'Road · FTL': '#ff9d5c',
  'Road · LTL': '#cf6bff',
  Rail: '#59c7d8',
}
const fallbackModeColors = ['#8d7cff', '#ff72bc', '#ff9d5c', '#56c6d8']

type SelectedShipment = {
  shipment: Shipment
  investigation: Investigation
  recommendation: Recommendation
  etaAssessment: EtaAssessment
  pocAssessment: PocAssessment
}

function ShipmentTrends({ shipments }: { shipments: Shipment[] }) {
  const [hoveredDate, setHoveredDate] = useState<string | null>(null)
  const [hoveredMode, setHoveredMode] = useState<string | null>(null)
  const modeSummary = useMemo(() => {
    const uniqueShipments = new Map<string, Shipment>()
    shipments.forEach(shipment => {
      if (!uniqueShipments.has(shipment.id)) uniqueShipments.set(shipment.id, shipment)
    })
    const counts = new Map<string, number>()
    uniqueShipments.forEach(shipment => {
      const mode = displayMode(shipment.mode)
      counts.set(mode, (counts.get(mode) ?? 0) + 1)
    })
    const total = uniqueShipments.size
    const items = [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([name, count], index) => ({
        name,
        count,
        percentage: total ? Math.round(count / total * 100) : 0,
        color: modeColorPalette[name] ?? fallbackModeColors[index % fallbackModeColors.length],
      }))
    return { total, items }
  }, [shipments])
  const hoveredModeItem = modeSummary.items.find(item => item.name === hoveredMode)
  const donutRadius = 68
  const donutCircumference = 2 * Math.PI * donutRadius
  let segmentOffset = 0
  const modeSegments = modeSummary.items.map(item => {
    const length = modeSummary.total ? item.count / modeSummary.total * donutCircumference : 0
    const segment = { ...item, length, offset: segmentOffset }
    segmentOffset += length
    return segment
  })
  const trendDays = useMemo(() => {
    const dates = Array.from({ length: 7 }, (_, index) => {
      const date = new Date()
      date.setHours(0, 0, 0, 0)
      date.setDate(date.getDate() - (6 - index))
      const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
      return { date, key }
    })
    const dateKeys = new Set(dates.map(({ key }) => key))
    const shipmentsByDate = new Map<string, Map<string, Shipment>>()
    shipments.forEach(shipment => {
      const key = shipment.plannedEta.slice(0, 10)
      if (!dateKeys.has(key)) return
      const dayShipments = shipmentsByDate.get(key) ?? new Map<string, Shipment>()
      if (!dayShipments.has(shipment.id)) dayShipments.set(shipment.id, shipment)
      shipmentsByDate.set(key, dayShipments)
    })
    return dates.map(({ date, key }, index) => {
      const dayShipments = [...(shipmentsByDate.get(key)?.values() ?? [])]
      const modes = new Map<string, number>()
      dayShipments.forEach(shipment => {
        const mode = displayMode(shipment.mode)
        modes.set(mode, (modes.get(mode) ?? 0) + 1)
      })
      return {
        date,
        key,
        shipments: dayShipments,
        modeCounts: [...modes.entries()].sort((a, b) => b[1] - a[1]),
        x: 76 + index * (628 / 6),
      }
    })
  }, [shipments])
  const maxCount = Math.max(0, ...trendDays.map(day => day.shipments.length))
  const yMax = Math.max(4, Math.ceil(maxCount / 4) * 4)
  const chartTop = 42
  const chartBottom = 186
  const chartPoints = trendDays.map(day => ({
    ...day,
    y: chartBottom - (day.shipments.length / yMax) * (chartBottom - chartTop),
  }))
  const hoveredDay = chartPoints.find(day => day.key === hoveredDate)
  const formatAxisDate = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' })
  const formatTooltipDate = new Intl.DateTimeFormat(undefined, { month: 'long', day: 'numeric', year: 'numeric' })

  return <section className="performance-card" aria-labelledby="performance-title">
    <div className="section-heading">
      <div>
        <p className="eyebrow">Network health</p>
        <h2 id="performance-title">Shipment Trends</h2>
      </div>
    </div>
    <div className="performance-content">
      <div className="trend-panel">
        <div className="chart-heading">
          <div><strong>Shipment Volume Overview (Last 7 Days)</strong></div>
        </div>
        <div className="chart-stage" onMouseLeave={() => setHoveredDate(null)}>
          <svg className="performance-chart" viewBox="0 0 720 230" role="group" aria-labelledby="trend-title trend-description" preserveAspectRatio="none">
            <title id="trend-title">Shipment counts by planned arrival date for the last seven days</title>
            <desc id="trend-description">Each data point represents the number of unique shipment IDs scheduled for that date. Focus or hover a point for shipment details.</desc>
            <defs>
              <linearGradient id="trend-line-gradient" x1="0" x2="1" y1="0" y2="0">
                <stop offset="0%" stopColor="#9b7bff" />
                <stop offset="55%" stopColor="#c47bff" />
                <stop offset="100%" stopColor="#ff72bc" />
              </linearGradient>
              <linearGradient id="trend-area-gradient" x1="0" x2="0" y1="0" y2="1">
                <stop offset="0%" stopColor="#aa7dff" stopOpacity=".24" />
                <stop offset="100%" stopColor="#aa7dff" stopOpacity="0" />
              </linearGradient>
              <filter id="trend-line-glow" x="-20%" y="-50%" width="140%" height="200%">
                <feGaussianBlur stdDeviation="3" />
              </filter>
              <filter id="trend-point-glow" x="-100%" y="-100%" width="300%" height="300%">
                <feGaussianBlur stdDeviation="3" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>
            <text x="12" y="114" textAnchor="middle" className="chart-axis-title" transform="rotate(-90 12 114)">Shipments</text>
            {[0, 1, 2, 3, 4].map(tick => {
              const value = yMax * tick / 4
              const y = chartBottom - (chartBottom - chartTop) * tick / 4
              return <g key={tick}>
                <line x1="58" y1={y} x2="710" y2={y} className="chart-grid" />
                <text x="48" y={y + 4} textAnchor="end" className="chart-axis">{value}</text>
              </g>
            })}
            <polygon points={`${chartPoints[0].x},${chartBottom} ${chartPoints.map(point => `${point.x},${point.y}`).join(' ')} ${chartPoints[chartPoints.length - 1].x},${chartBottom}`} className="chart-area" />
            <polyline points={chartPoints.map(point => `${point.x},${point.y}`).join(' ')} className="chart-line-glow" />
            <polyline points={chartPoints.map(point => `${point.x},${point.y}`).join(' ')} className="chart-line" />
            {chartPoints.map(point => {
              const count = point.shipments.length
              const pointLabel = `${formatTooltipDate.format(point.date)}: ${count} ${count === 1 ? 'shipment' : 'shipments'}`
              return <g
                key={point.key}
                className="chart-point-group"
                role="img"
                tabIndex={0}
                aria-label={pointLabel}
                aria-describedby={hoveredDate === point.key ? 'shipment-trend-tooltip' : undefined}
                onMouseEnter={() => setHoveredDate(point.key)}
                onFocus={() => setHoveredDate(point.key)}
                onBlur={() => setHoveredDate(null)}
              >
                <title>{pointLabel}. Shipment IDs: {point.shipments.map(shipment => shipment.id).join(', ') || 'None'}. Shipments by mode: {point.modeCounts.map(([mode, modeCount]) => `${mode} ${modeCount}`).join(', ') || 'None'}.</title>
                <circle cx={point.x} cy={point.y} r="6" className="chart-point" />
                <text x={point.x} y={Math.max(28, point.y - 12)} textAnchor="middle" className="chart-count">{count}</text>
              </g>
            })}
            {chartPoints.map(point => <text key={`date-${point.key}`} x={point.x} y="220" textAnchor="middle" className="chart-date">{formatAxisDate.format(point.date)}</text>)}
          </svg>
          {hoveredDay && <div
            id="shipment-trend-tooltip"
            className="chart-tooltip"
            role="tooltip"
            style={{
              left: `${hoveredDay.x / 720 * 100}%`,
              top: `${Math.min(48, Math.max(8, hoveredDay.y - 50))}px`,
              transform: hoveredDay.x / 720 < 0.25 ? 'translateX(0)' : hoveredDay.x / 720 > 0.75 ? 'translateX(-100%)' : 'translateX(-50%)',
            }}
          >
            <strong>Date</strong>
            <p>{formatTooltipDate.format(hoveredDay.date)}</p>
            <p>Total shipments: <b>{hoveredDay.shipments.length}</b></p>
            <div className="chart-tooltip-section"><span>Shipment IDs</span>{hoveredDay.shipments.length ? <ul>{hoveredDay.shipments.map(shipment => <li key={shipment.id}>{shipment.id}</li>)}</ul> : <p>None</p>}</div>
            <div className="chart-tooltip-section"><span>Shipments by mode</span>{hoveredDay.modeCounts.length ? <ul>{hoveredDay.modeCounts.map(([mode, count]) => <li key={mode}>{mode}: {count}</li>)}</ul> : <p>None</p>}</div>
          </div>}
        </div>
      </div>
      <div className="mode-panel">
        <div className="mode-heading"><div><strong>Shipments by mode</strong><span>Matching shipment list</span></div><Icon name="package" /></div>
        <div className="mode-chart-layout" onMouseLeave={() => setHoveredMode(null)}>
          <div className="mode-donut-stage">
            <svg className="mode-donut" viewBox="0 0 180 180" role="img" aria-labelledby="mode-chart-title mode-chart-description">
              <title id="mode-chart-title">Shipment distribution by transportation mode</title>
              <desc id="mode-chart-description">{modeSummary.total} unique shipments across {modeSummary.items.length} transportation modes.</desc>
              <circle cx="90" cy="90" r={donutRadius} className="mode-donut-track" />
              <g transform="rotate(-90 90 90)">
                {modeSegments.map(item => (
                  <circle
                    key={item.name}
                    cx="90"
                    cy="90"
                    r={donutRadius}
                    className="mode-donut-segment"
                    stroke={item.color}
                    strokeDasharray={`${item.length} ${donutCircumference - item.length}`}
                    strokeDashoffset={-item.offset}
                    tabIndex={0}
                    role="img"
                    aria-label={`${item.name}: ${item.count} shipments, ${item.percentage}%`}
                    aria-describedby={hoveredMode === item.name ? 'mode-chart-tooltip' : undefined}
                    onMouseEnter={() => setHoveredMode(item.name)}
                    onFocus={() => setHoveredMode(item.name)}
                    onBlur={() => setHoveredMode(null)}
                  >
                    <title>{item.name}: {item.count} shipments ({item.percentage}%)</title>
                  </circle>
                ))}
              </g>
              <text x="90" y="87" className="mode-donut-total">{modeSummary.total}</text>
              <text x="90" y="107" className="mode-donut-label">Shipments</text>
            </svg>
            {hoveredModeItem && <div id="mode-chart-tooltip" className="mode-chart-tooltip" role="tooltip">
              <i style={{ backgroundColor: hoveredModeItem.color }} />
              <span>{hoveredModeItem.name}</span>
              <strong>{hoveredModeItem.count}</strong>
              <small>{hoveredModeItem.percentage}%</small>
            </div>}
          </div>
          {modeSummary.items.length ? <ul className="mode-legend">
            {modeSummary.items.map(item => <li
              key={item.name}
              className="mode-legend-item"
              tabIndex={0}
              aria-describedby={hoveredMode === item.name ? 'mode-chart-tooltip' : undefined}
              onMouseEnter={() => setHoveredMode(item.name)}
              onFocus={() => setHoveredMode(item.name)}
              onBlur={() => setHoveredMode(null)}
            >
              <i style={{ backgroundColor: item.color }} />
              <span>{item.name}</span>
              <strong>{item.count}</strong>
              <small>{item.percentage}%</small>
            </li>)}
          </ul> : <p className="mode-empty">Mode mix will appear when shipment data is available.</p>}
        </div>
      </div>
    </div>
  </section>
}

export default function ShipmentsPage({ hash }: { hash: string }) {
  const [shipments, setShipments] = useState<Shipment[]>([])
  const [listState, setListState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [detailState, setDetailState] = useState<'loading' | 'ready' | 'error' | 'not-found'>('loading')
  const [selected, setSelected] = useState<SelectedShipment | null>(null)
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('All')
  const [mode, setMode] = useState('All')
  const [page, setPage] = useState(1)
  const [reloadKey, setReloadKey] = useState(0)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarSelection, setSidebarSelection] = useState<'shipments' | 'agent' | 'alerts' | 'history'>('shipments')
  const [assistantOpen, setAssistantOpen] = useState(false)
  const [assistantPresentation, setAssistantPresentation] = useState<'floating' | 'docked'>('floating')
  const [explanation, setExplanation] = useState<{ shipmentId: string; nonce: number } | null>(null)
  const isInvestigation = hash.startsWith('#shipments/')
  const selectedId = isInvestigation ? hash.slice('#shipments/'.length) : ''

  useEffect(() => {
    if (hash.startsWith('#shipments')) setSidebarSelection('shipments')
    if (hash === '#shipments') setSidebarOpen(false)
  }, [hash])

  useEffect(() => {
    if (isInvestigation) return
    const controller = new AbortController()
    setListState('loading')
    fetchShipments(controller.signal)
      .then(data => { setShipments(data); setListState('ready') })
      .catch(() => { if (!controller.signal.aborted) setListState('error') })
    return () => controller.abort()
  }, [isInvestigation, reloadKey])

  useEffect(() => {
    if (!isInvestigation) return
    const controller = new AbortController()
    setSelected(null)
    setDetailState('loading')
    let id: string
    try {
      id = decodeURIComponent(selectedId)
    } catch {
      setDetailState('not-found')
      return
    }
    fetchShipment(id, controller.signal)
      .then(data => { setSelected(data); setDetailState('ready') })
      .catch(error => {
        if (!controller.signal.aborted) setDetailState(error instanceof ShipmentNotFound ? 'not-found' : 'error')
      })
    return () => controller.abort()
  }, [isInvestigation, selectedId])

  const modes = useMemo(() => [...new Set(shipments.map(shipment => shipment.mode).filter(Boolean))].sort(), [shipments])
  const filtered = useMemo(() => {
    const search = query.trim().toLowerCase()
    return shipments.filter(shipment =>
      `${shipment.id} ${shipment.origin} ${shipment.destination} ${shipment.carrier} ${displayMode(shipment.mode)}`.toLowerCase().includes(search)
      && (status === 'All' || shipment.arrivalStatus === status)
      && (mode === 'All' || shipment.mode === mode))
  }, [query, status, mode, shipments])
  const counts = categories.map(category => shipments.filter(shipment => shipment.arrivalStatus === category).length)
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pages)
  const clear = () => { setQuery(''); setStatus('All'); setMode('All'); setPage(1) }
  const openShipment = (id: string) => { window.location.hash = `#shipments/${encodeURIComponent(id)}` }
  return <div className="shipment-app">
    <header className="shipment-header">
      <div className={`header-sidebar-slot ${sidebarOpen ? '' : 'collapsed'}`}>
        {sidebarOpen && <span className="header-workspace-title">SBD Workspace</span>}
        <button type="button" className="header-sidebar-toggle" onClick={() => setSidebarOpen(!sidebarOpen)} aria-label={sidebarOpen ? 'Collapse navigation' : 'Expand navigation'} aria-expanded={sidebarOpen}>
          {sidebarOpen ? <ChevronLeft aria-hidden="true" /> : <ChevronRight aria-hidden="true" />}
        </button>
      </div>
      <a href="#" className="shipment-brand" aria-label="Stanley Black & Decker home"><img src={sbdLogo} alt="Stanley Black & Decker" /></a>
      <img className="yash-brand" src={yashLogo} alt="YASH Technologies" />
      <div className="header-divider" aria-hidden="true" />
      <strong className="shipment-product">Smart Inbound Intelligence</strong>
      <span className="demo-badge"><i /> Demo data</span>
      <div className="header-actions">
        <button type="button" className="assistant-trigger" onClick={() => {
          if (assistantOpen) {
            setAssistantOpen(false)
          } else {
            setAssistantPresentation('docked')
            setAssistantOpen(true)
          }
        }} aria-label={assistantOpen ? 'Close AI assistant' : 'Open AI assistant'} aria-expanded={assistantOpen} aria-controls="assistant-panel">
          <Icon name="sparkle" /><span>{assistantOpen ? 'Close assistant' : 'AI assistant'}</span>
        </button>
        <div className="shipment-user"><span className="user-avatar">PG</span><span className="user-name">Pratham Ghare</span></div>
      </div>
    </header>

    <div className="shipment-layout">
      <aside className={`shipment-sidebar ${sidebarOpen ? '' : 'collapsed'}`} aria-label="Workspace navigation">
        <nav>
          <a className={sidebarSelection === 'shipments' ? 'sidebar-active' : undefined} href="#shipments" aria-current={sidebarSelection === 'shipments' ? 'page' : undefined} title="Active shipments" aria-label="Active shipments" onClick={() => setSidebarSelection('shipments')}><Icon name="truck" />{sidebarOpen && <span>Active shipments</span>}</a>
          <button type="button" className={sidebarSelection === 'agent' ? 'sidebar-active' : undefined} aria-pressed={sidebarSelection === 'agent'} onClick={() => setSidebarSelection('agent')} title="Agent coming soon" aria-label="Agent coming soon"><Icon name="users" />{sidebarOpen && <span>Agent<small>Coming soon</small></span>}</button>
          <button type="button" className={sidebarSelection === 'alerts' ? 'sidebar-active' : undefined} aria-pressed={sidebarSelection === 'alerts'} onClick={() => setSidebarSelection('alerts')} title="Alerts coming soon" aria-label="Alerts coming soon"><Icon name="alert" />{sidebarOpen && <span>Alerts<small>Coming soon</small></span>}</button>
          <button type="button" className={sidebarSelection === 'history' ? 'sidebar-active' : undefined} aria-pressed={sidebarSelection === 'history'} onClick={() => setSidebarSelection('history')} title="History coming soon" aria-label="History coming soon"><Icon name="clock" />{sidebarOpen && <span>History<small>Coming soon</small></span>}</button>
        </nav>
        <a className="back-home" href="#" title="Back to home" aria-label="Back to home"><Icon name="home" />{sidebarOpen && <span>Back to home</span>}</a>
      </aside>

      <main className={`shipment-content ${assistantOpen && assistantPresentation === 'docked' ? 'assistant-docked' : 'assistant-closed'}`}>
        <section className="shipment-workspace" aria-label="Active shipments">
          {isInvestigation ? (
            detailState === 'loading' || (detailState === 'ready' && (!selected || encodeURIComponent(selected.shipment.id) !== selectedId))
              ? <p className="state-message" role="status"><span className="loading-mark" />Loading shipment details…</p>
              : detailState === 'error'
                ? <div className="state-error" role="alert"><a className="back-button" href="#shipments">← Back to shipments</a><p>Shipment details are unavailable. Please check the backend and try again.</p></div>
                : detailState === 'not-found'
                  ? <InvestigationPage shipment={undefined} />
                  : <InvestigationPage shipment={selected?.shipment} detail={selected?.investigation} recommendation={selected?.recommendation} etaAssessment={selected?.etaAssessment} pocAssessment={selected?.pocAssessment} onExplain={id => {
                    setAssistantPresentation('floating')
                    setAssistantOpen(true)
                    setExplanation(previous => ({ shipmentId: id, nonce: (previous?.nonce ?? 0) + 1 }))
                  }} />
          ) : listState === 'loading' ? (
            <p className="state-message" role="status"><span className="loading-mark" />Loading active shipments…</p>
          ) : listState === 'error' ? (
            <div className="state-error" role="alert"><strong>Shipment data unavailable</strong><p>We couldn’t load active shipments. Check the connection and try again.</p><button type="button" className="retry-button" onClick={() => setReloadKey(key => key + 1)}>Retry</button></div>
          ) : (
            <>
              <div className="page-heading">
                <div className="title-row"><div><h1>Active shipments</h1><p className="shipment-subtitle">Snapshot of the shipment data currently available to this workspace.</p></div><span className="snapshot-indicator"><i /> Demo snapshot</span></div>
              </div>

              <section className="overview-section" aria-labelledby="overview-title">
                <div className="section-heading compact-heading"><div><p className="eyebrow">At a glance</p><h2 id="overview-title">Shipment overview</h2></div><span className="data-context"><Icon name="clock" /> Current snapshot</span></div>
                <div className="summary-cards">
                  <article className="summary-item total"><span className="summary-icon"><Icon name="package" /></span><div><span className="summary-label">Active shipments</span><strong>{shipments.length}</strong></div><span className="summary-meter" aria-hidden="true"><span style={{ width: shipments.length ? '100%' : '0%' }} /></span></article>
                  {categories.map((category, index) => {
                    const share = shipments.length ? counts[index] / shipments.length * 100 : 0
                    return <article className={`summary-item category-${index}`} key={category}>
                      <span className="summary-icon"><Icon name={['check', 'alert', 'info'][index]} /></span>
                      <div><span className="summary-label">{category}</span><strong>{counts[index]}</strong></div>
                      <span className="summary-meter" aria-hidden="true"><span style={{ width: `${share}%` }} /></span>
                    </article>
                  })}
                </div>
              </section>

              <ShipmentTrends shipments={filtered} />

              <section className="shipment-list-section" aria-labelledby="shipment-list-title">
                <div className="section-heading list-heading"><div><p className="eyebrow">Your network</p><h2 id="shipment-list-title">Shipment list <span className="result-count">{filtered.length}</span><Icon name="arrow" className="shipment-list-arrow" /></h2></div></div>
                <div className="shipment-filters" role="search">
                  <label className="search-field"><Icon name="search" /><span className="sr-only">Search shipment ID</span><input type="search" placeholder="Search shipment ID" value={query} onChange={event => { setQuery(event.target.value); setPage(1) }} /></label>
                  <label><span className="sr-only">Filter by arrival status</span><Icon name="filter" /><select value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}><option value="All">Arrival: All</option>{categories.map(category => <option key={category}>{category}</option>)}</select></label>
                  <label><span className="sr-only">Filter by transport mode</span><Icon name="package" /><select value={mode} onChange={event => { setMode(event.target.value); setPage(1) }}><option value="All">Mode: All</option>{modes.map(value => <option key={value} value={value}>{displayMode(value)}</option>)}</select></label>
                  <button className="clear-filters" type="button" onClick={clear} disabled={!query && status === 'All' && mode === 'All'}>Clear filters</button>
                </div>
                {shipments.length ? <ShipmentList shipments={filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize)} onSelect={openShipment} /> : <p className="shipment-empty" role="status">No active shipments are available yet.</p>}
                <div className="pagination"><span>Showing {filtered.length ? (currentPage - 1) * pageSize + 1 : 0}–{Math.min(currentPage * pageSize, filtered.length)} of {filtered.length} shipments</span><div><button type="button" disabled={currentPage <= 1} onClick={() => setPage(currentPage - 1)} aria-label="Previous page">‹</button><span>Page {currentPage} of {pages}</span><button type="button" disabled={currentPage >= pages} onClick={() => setPage(currentPage + 1)} aria-label="Next page">›</button></div></div>
              </section>
            </>
          )}
        </section>
        <AssistantPanel
          explanation={explanation}
          shipments={shipments}
          shipmentDataReady={listState === 'ready'}
          open={assistantOpen}
          presentation={assistantPresentation}
          onOpen={() => {
            setAssistantPresentation('floating')
            setAssistantOpen(true)
          }}
          onClose={() => setAssistantOpen(false)}
          shipmentId={isInvestigation && detailState === 'ready' && selected && encodeURIComponent(selected.shipment.id) === selectedId ? selected.shipment.id : null}
        />
      </main>
    </div>
  </div>
}
