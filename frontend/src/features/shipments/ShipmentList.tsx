import type { Shipment } from './types'
import { displayDate, displayMode, displayStatus, modeIcon } from './mockShipments'
import Icon from './Icon'

const statusIcon = (status: string) => status === 'On track' ? 'check' : status === 'Delayed' ? 'alert' : 'info'

export default function ShipmentList({ shipments, onSelect }: { shipments: readonly Shipment[]; onSelect: (id: string) => void }) {
  if (!shipments.length) return <p className="shipment-empty" role="status">No shipments match your search and filters. Clear filters to see the full list.</p>
  return <>
    <div className="shipment-table-wrap">
      <p className="table-scroll-cue"><span>Swipe or scroll horizontally to view all shipment details</span><Icon name="arrow" /></p>
      <table className="shipment-table">
        <thead><tr><th scope="col">Shipment ID</th><th scope="col">Route</th><th scope="col">Mode</th><th scope="col">Forwarding agent</th><th scope="col">Planned arrival</th><th scope="col">Arrival status</th><th scope="col">Stage</th><th scope="col"><span className="sr-only">Investigation</span></th></tr></thead>
        <tbody>{shipments.map(shipment => <tr key={shipment.id}>
          <td><button className="shipment-id" type="button" onClick={() => onSelect(shipment.id)}>{shipment.id}</button></td>
          <td><span className="route-value">{shipment.origin || 'Not available'}<span aria-hidden="true">→</span>{shipment.destination || 'Not available'}</span></td>
          <td><span className="mode"><Icon name={modeIcon(shipment.mode)} />{displayMode(shipment.mode)}</span></td>
          <td>{shipment.carrier || 'Not available'}</td>
          <td>{displayDate(shipment.plannedEta)}</td>
          <td><span className={`status-badge ${shipment.arrivalStatus.toLowerCase().replace(' ', '-')}`}><Icon name={statusIcon(shipment.arrivalStatus)} />{shipment.arrivalStatus}</span></td>
          <td>{displayStatus(shipment.status)}</td>
          <td><button className="select-shipment" type="button" aria-label={`Open investigation for shipment ${shipment.id}`} onClick={() => onSelect(shipment.id)}><span aria-hidden="true">↗</span></button></td>
        </tr>)}</tbody>
      </table>
    </div>
    <div className="shipment-mobile-list" aria-label="Shipments">
      {shipments.map(shipment => <article className="shipment-mobile-card" key={shipment.id}>
        <div className="mobile-card-heading">
          <button className="shipment-id" type="button" onClick={() => onSelect(shipment.id)}>{shipment.id}</button>
          <span className={`status-badge ${shipment.arrivalStatus.toLowerCase().replace(' ', '-')}`}><Icon name={statusIcon(shipment.arrivalStatus)} />{shipment.arrivalStatus}</span>
        </div>
        <p className="mobile-card-route"><Icon name="arrow" /><span>{shipment.origin || 'Not available'} → {shipment.destination || 'Not available'}</span></p>
        <dl className="mobile-card-details">
          <div><dt>Mode</dt><dd><span className="mode"><Icon name={modeIcon(shipment.mode)} />{displayMode(shipment.mode)}</span></dd></div>
          <div><dt>Forwarding agent</dt><dd>{shipment.carrier || 'Not available'}</dd></div>
          <div><dt>Planned arrival</dt><dd>{displayDate(shipment.plannedEta)}</dd></div>
          <div><dt>Stage</dt><dd>{displayStatus(shipment.status)}</dd></div>
        </dl>
        <div className="mobile-card-footer">
          <span className="mobile-investigation-note">Investigation details</span>
          <button className="mobile-investigate" type="button" onClick={() => onSelect(shipment.id)}>Open investigation<Icon name="arrow" /></button>
        </div>
      </article>)}
    </div>
  </>
}
