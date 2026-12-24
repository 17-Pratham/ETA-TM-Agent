import { useEffect, useMemo, useState } from 'react'
import sbdLogo from '../../assets/branding/sbd-logo.png'
import yashLogo from '../../assets/branding/yash-technologies-supplied.png'
import { displayMode } from './mockShipments'
import { fetchShipments, fetchShipment, ShipmentNotFound } from './shipmentService'
import type { Shipment } from './types'
import type { Investigation, Recommendation, EtaAssessment, PocAssessment, HistoricalEvidence } from './investigationData'
import ShipmentList from './ShipmentList'
import InvestigationPage from './InvestigationPage'
import AssistantPanel from './AssistantPanel'
import Icon from './Icon'
import './shipments.css'

const categories = ['On track', 'Delayed', 'Not assessed'] as const
const pageSize = 10

export default function ShipmentsPage({ hash }: { hash: string }) {
  const [shipments, setShipments] = useState<Shipment[]>([])
  const [listState, setListState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [detailState, setDetailState] = useState<'loading' | 'ready' | 'error' | 'not-found'>('loading')
  const [selected, setSelected] = useState<{ shipment: Shipment; investigation: Investigation; recommendation: Recommendation; etaAssessment: EtaAssessment; pocAssessment: PocAssessment; historicalEvidence: HistoricalEvidence } | null>(null)
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('All')
  const [mode, setMode] = useState('All')
  const [page, setPage] = useState(1)
  const isInvestigation = hash.startsWith('#shipments/')
  const selectedId = isInvestigation ? hash.slice('#shipments/'.length) : ''
  useEffect(() => {
    if (isInvestigation) return
    const controller = new AbortController()
    setListState('loading')
    fetchShipments(controller.signal).then(data => { setShipments(data); setListState('ready') }).catch(() => { if (!controller.signal.aborted) setListState('error') })
    return () => controller.abort()
  }, [isInvestigation])
  useEffect(() => {
    if (!isInvestigation) return
    const controller = new AbortController()
    setSelected(null)
    setDetailState('loading')
    let id: string
    try { id = decodeURIComponent(selectedId) } catch { setDetailState('not-found'); return }
    fetchShipment(id, controller.signal).then(data => { setSelected(data); setDetailState('ready') }).catch(error => { if (!controller.signal.aborted) setDetailState(error instanceof ShipmentNotFound ? 'not-found' : 'error') })
    return () => controller.abort()
  }, [isInvestigation, selectedId])
  const modes = useMemo(() => [...new Set(shipments.map(s => s.mode))].sort(), [shipments])
  const selectShipment = (id: string) => { window.location.hash = `#shipments/${encodeURIComponent(id)}` }
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [assistantOpen, setAssistantOpen] = useState(true)
  const [explanation, setExplanation] = useState<{ shipmentId: string; nonce: number } | null>(null)
  const filtered = useMemo(() => {
    const search = query.trim().toLowerCase()
    return shipments.filter(s => `${s.id} ${s.origin} ${s.destination} ${s.carrier} ${displayMode(s.mode)}`.toLowerCase().includes(search) && (status === 'All' || s.arrivalStatus === status) && (mode === 'All' || s.mode === mode))
  }, [query, status, mode, shipments])
  const counts = categories.map(category => shipments.filter(s => s.arrivalStatus === category).length)
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const currentPage = Math.min(page, pages)
  const clear = () => { setQuery(''); setStatus('All'); setMode('All'); setPage(1) }
  return <div className="shipment-app"><header className="shipment-header"><button className="sidebar-toggle" onClick={() => setSidebarOpen(!sidebarOpen)} aria-label={sidebarOpen ? 'Collapse navigation' : 'Expand navigation'} aria-expanded={sidebarOpen}><Icon name="menu" /></button><a href="#" className="shipment-brands" aria-label="Return to landing page"><img src={sbdLogo} alt="Stanley Black & Decker" /><img src={yashLogo} alt="YASH Technologies" /></a><strong className="shipment-product">Smart Inbound Intelligence</strong><div className="header-actions"><button className="assistant-trigger" onClick={() => setAssistantOpen(!assistantOpen)} aria-expanded={assistantOpen} aria-controls="assistant-panel"><Icon name="sparkle" /> {assistantOpen ? 'Close assistant' : 'Open assistant'}</button><span className="shipment-user"><Icon name="user" /> Pratham Ghare</span></div></header>
    <div className="shipment-layout"><aside className={`shipment-sidebar ${sidebarOpen ? '' : 'collapsed'}`} aria-label="Workspace navigation"><nav><a className="sidebar-active" href="#shipments" aria-current="page" title="Active shipments" aria-label="Active shipments"><Icon name="truck" />{sidebarOpen && <span>Active shipments</span>}</a><button disabled title="Agent coming soon" aria-label="Agent coming soon"><Icon name="users" />{sidebarOpen && <span>Agent <small>Coming soon</small></span>}</button><button disabled title="Alerts coming soon" aria-label="Alerts coming soon"><Icon name="alert" />{sidebarOpen && <span>Alerts <small>Coming soon</small></span>}</button><button disabled title="History coming soon" aria-label="History coming soon"><Icon name="clock" />{sidebarOpen && <span>History <small>Coming soon</small></span>}</button></nav><a className="back-home" href="#" title="Back to home" aria-label="Back to home"><Icon name="home" />{sidebarOpen && <span>Back to home</span>}</a></aside>
      <main className={`shipment-content ${assistantOpen ? '' : 'assistant-closed'}`}><section className="shipment-workspace" aria-label="Active shipments">
        {isInvestigation ? ((detailState === 'loading' || (detailState === 'ready' && (!selected || encodeURIComponent(selected.shipment.id) !== selectedId))) ? <p role="status">Loading shipment details?</p> : detailState === 'error' ? <div role="alert"><a className="back-button" href="#shipments">? Back to shipments</a><p>Shipment details are unavailable. Please check the backend and try again.</p></div> : detailState === 'not-found' ? <InvestigationPage shipment={undefined} /> : <InvestigationPage shipment={selected?.shipment} detail={selected?.investigation} recommendation={selected?.recommendation} etaAssessment={selected?.etaAssessment} pocAssessment={selected?.pocAssessment} historicalEvidence={selected?.historicalEvidence} onExplain={id => { setAssistantOpen(true); setExplanation(previous => ({ shipmentId: id, nonce: (previous?.nonce ?? 0) + 1 })) }} />) : listState === 'loading' ? <p role="status">Loading active shipments?</p> : listState === 'error' ? <p role="alert">Active shipments are unavailable. Please check the backend and try again.</p> : <><div className="title-row"><div><h1>SBD Smart Inbound Intelligence <span>✦ &nbsp; Active shipments</span></h1><p className="shipment-subtitle">Monitor shipment stages and reported arrival estimates.</p></div></div>
        <div className="shipment-summary"><div className="summary-cards"><div className="summary-item total"><Icon name="truck" /><div><strong>{shipments.length}</strong><span>Active shipments</span></div></div>{categories.map((category, i) => <div className={`summary-item category-${i}`} key={category}><Icon name={['check','alert','info'][i]} /><div><strong>{counts[i]}</strong><span>{category}</span></div></div>)}</div><div className="summary-breakdown"><strong>Arrival status breakdown</strong><div className="status-bar" aria-label={categories.map((c, i) => `${c}: ${counts[i]}`).join(', ')}>{categories.map((category, i) => <span key={category} className={`segment-${i}`} style={{ width: `${shipments.length ? counts[i] / shipments.length * 100 : 0}%` }} />)}</div><div className="legend">{categories.map((category, i) => <span key={category}><i className={`segment-${i}`} />{category} ({counts[i]})</span>)}</div></div></div><p className="summary-caption">Summary: all active shipments · Arrival assessment is provisional</p>
        <div className="shipment-filters"><label className="search-field"><Icon name="search" /><span className="sr-only">Search shipment ID, route or forwarding agent</span><input type="search" placeholder="Search shipment, route or forwarding agent" value={query} onChange={e => { setQuery(e.target.value); setPage(1) }} /></label><label><span className="sr-only">Filter by arrival status</span><select value={status} onChange={e => { setStatus(e.target.value); setPage(1) }}><option value="All">Arrival: All</option>{categories.map(s => <option key={s}>{s}</option>)}</select></label><label><span className="sr-only">Filter by mode</span><select value={mode} onChange={e => { setMode(e.target.value); setPage(1) }}><option value="All">Mode: All</option>{modes.map(m => <option key={m} value={m}>{displayMode(m)}</option>)}</select></label><button className="clear-filters" onClick={clear}>Clear filters</button></div>
        {shipments.length ? <ShipmentList shipments={filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize)} onSelect={selectShipment} /> : <p className="shipment-empty">No active shipments are available.</p>}
        <div className="pagination"><span>Showing {filtered.length ? (currentPage - 1) * pageSize + 1 : 0}–{Math.min(currentPage * pageSize, filtered.length)} of {filtered.length} shipments</span><div><button disabled={currentPage <= 1} onClick={() => setPage(currentPage - 1)} aria-label="Previous page">‹</button><span>Page {currentPage} of {pages}</span><button disabled={currentPage >= pages} onClick={() => setPage(currentPage + 1)} aria-label="Next page">›</button></div></div></>}
      </section><AssistantPanel onInvestigation={(id, etaAssessment, pocAssessment) => setSelected(current => current?.shipment.id === id ? { ...current, etaAssessment, pocAssessment } : current)} explanation={explanation} open={assistantOpen} onClose={() => setAssistantOpen(false)} shipmentId={isInvestigation && detailState === 'ready' && selected && encodeURIComponent(selected.shipment.id) === selectedId ? selected.shipment.id : null} /></main></div></div>
}


