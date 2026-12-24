import type { Leg, Milestone } from './investigationData'
import Icon from './Icon'
import { displayMode } from './mockShipments'

function Landmark({ kind }: { kind: 'origin' | 'port' | 'destination' | 'intermediate' }) {
  if (kind === 'port') return <svg className="landmark port" viewBox="0 0 100 70" aria-hidden="true"><path d="M6 62h89M15 62V17h58M44 17v45M24 17L44 3l20 14M44 3v14M73 17v26m-4 0h8l-2 5h-4zM22 62l22-44 22 44" fill="none" stroke="#aab4c0" strokeWidth="3"/><path d="M47 54h15v8H47zm17-8h17v16H64z" fill="#c7d0d9"/></svg>
  if (kind === 'intermediate') return <svg className="landmark" viewBox="0 0 100 70" aria-hidden="true"><path d="M8 62h84M20 62V35h20v27M44 62V20h25v42M73 62V43h14v19" fill="#d6dde4"/><path d="M50 27h5m5 0h5m-15 8h5m5 0h5M25 41h5m-5 7h5" stroke="#fff" strokeWidth="3"/></svg>
  return <svg className="landmark" viewBox="0 0 100 70" aria-hidden="true"><path d="M7 62h86M12 62V34l34-17 39 17v28" fill="#d5dce3" stroke="#adb7c2" strokeWidth="2"/><path d="M9 34l37-20 42 20M22 62V39h46v23" fill="none" stroke="#a7b2be" strokeWidth="3"/><path d="M29 62V45h13v17m7 0V45h13v17" fill="#f5f7f8"/><path d="M72 45h7v7h-7z" fill="#fff"/></svg>
}

function Vehicle({ mode }: { mode: string }) {
  if (mode === 'OCEAN') return <svg className="route-vehicle ship-art" viewBox="0 0 150 70" aria-hidden="true"><path d="M6 45h137l-14 17H20z" fill="#202933"/><path d="M17 42h112v5H17z" fill="#52606c"/><path d="M27 27h25v15H27zM32 20h13v7H32z" fill="#4c5966"/><path d="M59 25h23v17H59zm25 0h23v17H84zm25 0h18v17h-18z" fill="#f2b800"/><path d="M59 33h68M70 25v17m25-17v17m24-17v17" stroke="#fff4c3" strokeWidth="1.5"/><path d="M4 66q8-5 16 0t16 0 16 0 16 0 16 0 16 0 16 0 16 0 16 0" fill="none" stroke="#8cb8d4" strokeWidth="2"/></svg>
  if (mode.startsWith('ROAD')) return <svg className="route-vehicle truck-art" viewBox="0 0 120 65" aria-hidden="true"><path d="M7 18h66v30H7z" fill="#f2bd00"/><path d="M73 25h19l16 13v10H73z" fill="#263440"/><path d="M79 29h11l10 9H79z" fill="#c5dbe9"/><circle cx="30" cy="50" r="7" fill="#263440"/><circle cx="86" cy="50" r="7" fill="#263440"/><circle cx="30" cy="50" r="3" fill="#eef2f5"/><circle cx="86" cy="50" r="3" fill="#eef2f5"/></svg>
  if (mode === 'AIR' || mode === 'RAIL') return <div className="large-mode"><Icon name={mode === 'AIR' ? 'plane' : 'train'} /></div>
  return <div className="large-mode"><Icon name="package" /></div>
}

export default function RouteIllustration({ legs, route, milestones = [] }: { legs: Leg[]; route: string[]; milestones?: Milestone[] }) {
  const candidates = legs.filter(leg => leg.from && leg.to && leg.from !== leg.to)
  const movement = candidates.every((leg, i) => i === 0 || candidates[i - 1].to === leg.from) ? candidates : []
  const stops = movement.length ? [movement[0].from, ...movement.map(leg => leg.to)] : route
  if (!stops.length) return <p className="neutral-message">Route information is not available.</p>
  const activeLegIndex = movement.findIndex(leg => /IN_TRANSIT|CURRENT|ACTIVE|DEPARTED/i.test(leg.status))
  const currentMilestone = [...milestones].reverse().find(milestone => milestone.location && /IN_TRANSIT|CURRENT/i.test(milestone.status))
  const milestoneIndex = currentMilestone ? stops.findIndex(stop => currentMilestone.location.toLowerCase().includes(stop.toLowerCase()) || stop.toLowerCase().includes(currentMilestone.location.toLowerCase())) : -1
  const positionLabel = activeLegIndex >= 0 ? `Active leg: ${displayMode(movement[activeLegIndex].mode)}, ${movement[activeLegIndex].from} to ${movement[activeLegIndex].to}. Position on the leg is illustrative.` : milestoneIndex >= 0 ? `Reported milestone: ${stops[milestoneIndex]}.` : 'Current position is not available.'
  return <div className="route-scroll" role="region" aria-label={`Schematic shipment route. ${positionLabel}`} tabIndex={0}><div className="route-scene" style={{ minWidth: Math.max(510, stops.length * 110 + Math.max(0, stops.length - 1) * 95 + 24) }}><div className="route-cloud cloud-one"/><div className="route-cloud cloud-two"/><div className="route-track">{stops.map((place, i) => <div className="route-step" key={`${place}-${i}`}><div className="route-location"><Landmark kind={i === 0 ? 'origin' : i === stops.length - 1 ? 'destination' : /port/i.test(place) ? 'port' : 'intermediate'} /><span className={`route-pin ${activeLegIndex < 0 && i === milestoneIndex ? 'current-position' : ''}`}/><strong>{place}</strong></div>{i < stops.length - 1 && <div className={`route-segment ${movement[i]?.mode === 'OCEAN' ? 'ocean' : ''}`}><div className={`segment-vehicle ${i === activeLegIndex ? 'active-vehicle' : ''}`}>{movement[i] && <Vehicle mode={movement[i].mode} />}{i === activeLegIndex && <span className="vehicle-position-label">Current leg</span>}</div><span className="route-dash"/>{movement[i] && <small>{displayMode(movement[i].mode)}</small>}</div>}</div>)}</div></div><p className="route-position-note">{positionLabel}</p></div>
}
