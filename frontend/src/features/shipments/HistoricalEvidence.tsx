import type { HistoricalEvidence as HistoricalEvidenceData } from './investigationData'

export default function HistoricalEvidence({ history }: { history?: HistoricalEvidenceData }) {
  const exclusions = history ? Object.entries(history.excluded) : []
  return <article className="investigation-card historical-evidence"><div className="card-heading"><h3>Synthetic historical shipments</h3><small>Descriptive only · not an ETA prediction</small></div>
    {!history ? <p>Historical evidence is unavailable.</p> : <>
      <p><strong>{history.status === 'available' ? `${history.sampleSize} comparable completed shipments` : 'Insufficient comparable history'}</strong>{history.status !== 'available' && <> · {history.sampleSize} eligible; minimum {history.minimumSample}. {history.reason}</>}</p>
      {history.metrics && <p>Median transit: {history.metrics.medianTransitCalendarDays} calendar days. Arrived after the planned date: {history.metrics.lateCount} of {history.sampleSize} ({history.metrics.latePercent}%). {history.metrics.medianLateCalendarDays === null ? 'None arrived after the planned date.' : `Median delay among those shipments: ${history.metrics.medianLateCalendarDays} calendar days.`}</p>}
      <p>Matched origin: {history.matching.origin || 'unavailable'} · destination: {history.matching.destination || 'unavailable'} · mode: {history.matching.mode || 'unavailable'}{history.matching.carrier ? ` · carrier: ${history.matching.carrier}` : ' · all eligible carriers'}.</p>
      <small>Scenario cutoff: {history.asOf || 'unavailable'}. Excluded matching-route records: {exclusions.length ? exclusions.map(([reason, count]) => `${reason}: ${count}`).join('; ') : 'none'}. {history.limitations.join(' ')}</small>
    </>}
  </article>
}
