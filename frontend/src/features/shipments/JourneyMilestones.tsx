import type { Milestone } from './investigationData'
import Icon from './Icon'

import { groupMilestones, type State } from './milestoneView'

function dateTime(value: string, zone: string) {
  if (!value) return 'Not available'
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(value)
  if (!match) return 'Not available'
  return `${match[3]} ${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][Number(match[2]) - 1] || match[2]} ${match[1]}${match[4] ? `, ${match[4]}:${match[5]}` : ''} ${zone}`
}

const stateLabel: Record<State, string> = { completed: 'Completed', pending: 'Pending', delayed: 'Delayed', 'in-progress': 'In progress', unknown: 'Unknown' }

export default function JourneyMilestones({ events, referenceTime }: { events: Milestone[]; referenceTime?: string }) {
  const groups = groupMilestones(events, referenceTime)
  if (!groups.length) return <p className="neutral-message">No suitable milestones are available for this shipment.</p>
  return <div className="milestone-list" role="region" aria-label="Journey milestones" tabIndex={0}>{groups.map(({ event, reports, state }, index) => <div className="milestone" key={`${event.eventCode || event.name}-${index}`}>
    <div className="milestone-rail"><span className={`milestone-node ${state}`}><Icon name={state === 'completed' ? 'check' : state === 'pending' || state === 'in-progress' ? 'clock' : 'package'} /></span></div>
    <h4>{event.name || 'Milestone'}</h4><span className={`milestone-status ${state}`}>{stateLabel[state]}</span>
    <p>{event.location || 'Location not available'}</p>
    {event.actual && <p><b>Actual:</b> {dateTime(event.actual, event.zone)}</p>}{event.planned && <p><b>Planned:</b> {dateTime(event.planned, event.zone)}</p>}{event.estimated && <p><b>Estimated:</b> {dateTime(event.estimated, event.zone)}</p>}
    <details className="milestone-sources"><summary>Sources ({reports.length})</summary>{reports.map((report, i) => <div key={i}><small>{report.source || 'Source unavailable'}{report.recordKind ? ` · ${report.recordKind}` : ''}{report.updated ? ` · Updated ${dateTime(report.updated, report.zone)}` : ''}</small>{reports.length > 1 && <small>{report.name} · {report.location || 'Location unavailable'}{report.actual ? ` · Actual ${dateTime(report.actual, report.zone)}` : ''}{report.planned ? ` · Planned ${dateTime(report.planned, report.zone)}` : ''}{report.estimated ? ` · Estimated ${dateTime(report.estimated, report.zone)}` : ''}</small>}</div>)}</details>
  </div>)}</div>
}
