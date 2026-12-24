import type { Milestone } from './investigationData'

export type State = 'completed' | 'pending' | 'delayed' | 'in-progress' | 'unknown'
type Group = { event: Milestone; reports: Milestone[]; state: State; time: number | null; index: number }

function utcTime(value: string, zone: string): number | null {
  if (zone.toUpperCase() !== 'UTC' || !value) return null
  const normalized = value.trim().replace(' ', 'T')
  if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|\+00:00)?$/.test(normalized)) return null
  const time = Date.parse(/(?:Z|\+00:00)$/.test(normalized) ? normalized : `${normalized}Z`)
  return Number.isFinite(time) ? time : null
}

function stateFor(event: Milestone, referenceTime?: string): State {
  if (event.actual) return 'completed'
  const status = event.status.trim().toUpperCase().replaceAll(' ', '_')
  if (status === 'DELAYED') return 'delayed'
  if (status === 'IN_TRANSIT' || status === 'CURRENT' || status === 'IN_PROGRESS') return 'in-progress'
  if (status === 'PENDING' || status === 'PLANNED' || status === 'SCHEDULED') return 'pending'
  const time = utcTime(event.estimated || event.planned, event.zone)
  const reference = utcTime(referenceTime ?? '', 'UTC')
  return time !== null && reference !== null && time >= reference ? 'pending' : 'unknown'
}

// IDs and matching UTC event times are required; different reports and uncertain
// identities are never merged merely because their labels look similar.
function sameReport(a: Milestone, b: Milestone): boolean {
  if (!a.eventCode || !b.eventCode || !a.locationId || !b.locationId) return false
  if (a.eventCode.trim().toUpperCase() !== b.eventCode.trim().toUpperCase() || a.locationId.trim().toUpperCase() !== b.locationId.trim().toUpperCase()) return false
  if (Boolean(a.actual) !== Boolean(b.actual)) return false
  if (a.actual && b.actual) {
    const time = utcTime(a.actual, a.zone)
    return time !== null && time === utcTime(b.actual, b.zone)
  }
  const plannedA = utcTime(a.planned, a.zone), plannedB = utcTime(b.planned, b.zone)
  const estimatedA = utcTime(a.estimated, a.zone), estimatedB = utcTime(b.estimated, b.zone)
  if ((a.planned && plannedA === null) || (b.planned && plannedB === null) || (a.estimated && estimatedA === null) || (b.estimated && estimatedB === null)) return false
  return (plannedA !== null || estimatedA !== null) && plannedA === plannedB && estimatedA === estimatedB && a.status.trim().toUpperCase() === b.status.trim().toUpperCase()
}

export function groupMilestones(events: Milestone[], referenceTime?: string): Group[] {
  const groups: Group[] = []
  events.forEach((event, index) => {
    const match = groups.find(group => group.reports.every(report => sameReport(report, event)))
    if (match) {
      match.reports.push(event)
      if (event.recordKind === 'scenario' && match.event.recordKind !== 'scenario') match.event = event
      return
    }
    const state = stateFor(event, referenceTime)
    groups.push({ event, reports: [event], state, time: utcTime(event.actual || event.estimated || event.planned, event.zone), index })
  })
  const rank = (state: State) => state === 'completed' ? 0 : state === 'unknown' ? 2 : 1
  return groups.sort((a, b) => rank(a.state) - rank(b.state) || (a.time !== null && b.time !== null ? a.time - b.time : a.time !== null ? -1 : b.time !== null ? 1 : 0) || (a.event.order > 0 && b.event.order > 0 ? a.event.order - b.event.order : 0) || a.index - b.index)
}
