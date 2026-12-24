import type { Shipment } from './types'
import { displayDate, displayMode, displayStatus, modeIcon } from './mockShipments'
import Icon from './Icon'

export default function ShipmentList({ shipments, onSelect }: { shipments: readonly Shipment[], onSelect: (id: string) => void }) {
  if (!shipments.length) return <p className="shipment-empty" role="status">No shipments match your search and filters. Clear filters to see the full list.</p>
  return <div className="shipment-table-wrap"><table className="shipment-table"><thead><tr><th>Shipment ID</th><th>Route (origin → destination)</th><th>Mode</th><th>Forwarding agent</th><th>Planned arrival</th><th>Arrival status</th><th>Stage</th><th><span className="sr-only">Select shipment</span></th></tr></thead><tbody>{shipments.map(s => <tr key={s.id}>
    <td title={s.id}><button className="shipment-id" onClick={() => onSelect(s.id)}>{s.id}</button></td><td title={`${s.origin || 'Not available'} → ${s.destination || 'Not available'}`}>{s.origin || 'Not available'} → {s.destination || 'Not available'}</td><td title={displayMode(s.mode)}><span className="mode"><Icon name={modeIcon(s.mode)} />{displayMode(s.mode)}</span></td><td title={s.carrier || 'Not available'}>{s.carrier || 'Not available'}</td><td title={displayDate(s.plannedEta)}>{displayDate(s.plannedEta)}</td><td title={s.arrivalStatus}><span className={`status-badge ${s.arrivalStatus.toLowerCase().replace(' ', '-')}`}><Icon name={s.arrivalStatus === 'On track' ? 'check' : s.arrivalStatus === 'Delayed' ? 'alert' : 'info'} />{s.arrivalStatus}</span></td><td title={displayStatus(s.status)}>{displayStatus(s.status)}</td><td><button className="select-shipment" aria-label={`Select shipment ${s.id}`} onClick={() => onSelect(s.id)}>›</button></td>
  </tr>)}</tbody></table></div>
}
