"""Conservative, deterministic source-based POC recommendation."""
from datetime import datetime, timedelta, timezone
from .milestones import same_milestone, provenance


def _utc(value):
    if not isinstance(value, str) or not value.endswith('Z'):
        return None
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return result.astimezone(timezone.utc)
    except ValueError:
        return None


def recommend(shipment, investigation):
    reference = investigation.get('referenceTime', '')
    clock = _utc(reference)
    output = {'status': 'Unable to recommend', 'method': 'Rule-based', 'ruleVersion': 'poc-source-v1',
              'arrival': None, 'scope': 'DC_ARRIVAL', 'destination': shipment.get('destination', ''),
              'referenceTime': reference or None, 'reasons': [], 'warnings': [], 'sourcesUsed': [],
              'confirmedMilestone': None, 'plannedReference': None}
    rows = investigation.get('sourceEtas', [])
    plans = [row for row in rows if row.get('source') == 'ECC' and row.get('value') and row.get('timeKind') == 'PLANNED']
    if len(plans) == 1:
        output['plannedReference'] = {key: plans[0].get(key, '') for key in ('value', 'scope', 'zone')}
    if not clock:
        output['reasons'].append('A valid UTC scenario replay time is unavailable.')
        return output

    # Actual milestone timestamps may be Excel-naive only when explicitly marked UTC.
    actuals = []
    for event in investigation.get('milestones', []):
        if event.get('zone') != 'UTC' or not event.get('actual'):
            continue
        value = event['actual'].replace(' ', 'T')
        actual = _utc(value if value.endswith('Z') else value + 'Z')
        if actual and actual <= clock:
            actuals.append((actual, event))
    if actuals:
        latest_time = max(t for t, _ in actuals)
        latest = [event for t, event in actuals if t == latest_time]
        if same_milestone(latest):
            event = latest[0]
            output['confirmedMilestone'] = {'name': event.get('name', ''), 'location': event.get('location', ''),
                                            'actual': latest_time.isoformat().replace('+00:00', 'Z'), 'zone': 'UTC', 'reports': provenance(latest)}
        else:
            output['warnings'].append('The latest confirmed milestones conflict; journey state is unresolved.')

    eligible = []
    ambiguous = False
    scenario_ids = set()
    for source in ('SAP_EM', 'FORWARDER'):
        matching = [row for row in rows if row.get('source') == source]
        if len(matching) != 1:
            output['warnings'].append(f'{source}: source record is missing or ambiguous.')
            ambiguous |= len(matching) > 1
            continue
        row = matching[0]
        if row.get('reason'):
            output['warnings'].append(f"{source}: {row['reason']}.")
            ambiguous = True
            continue
        if not row.get('value'):
            output['warnings'].append(f'{source}: no eligible source estimate is available.')
            continue
        if row.get('scope') != 'DC_ARRIVAL':
            output['warnings'].append(f'{source}: scope is not final destination (DC_ARRIVAL).')
            continue
        eta, received = _utc(row.get('value')), _utc(row.get('received'))
        if row.get('zone') != 'UTC' or row.get('timeKind') != 'ESTIMATED' or not eta or not received or not row.get('scenarioId'):
            output['warnings'].append(f'{source}: scope, timezone, timestamp or scenario is not interpretable.')
            continue
        if received > clock:
            output['warnings'].append(f'{source}: update was received after the replay time.')
            continue
        if clock - received > timedelta(hours=48) or row.get('stale') is not False:
            output['warnings'].append(f'{source}: update is stale or freshness is not established.')
            continue
        scenario_ids.add(row['scenarioId'])
        if actuals and eta < max(t for t, _ in actuals):
            output['warnings'].append(f'{source}: ETA precedes a confirmed actual milestone.')
            continue
        eligible.append((eta, row))
    if ambiguous:
        output['reasons'].append('Source records are ambiguous; precedence cannot be established.')
    elif len(scenario_ids) > 1:
        output['reasons'].append('Source records refer to different scenarios.')
    elif not eligible:
        output['reasons'].append('No recent, safely interpreted final-destination source estimate is available.')
    elif len({eta for eta, _ in eligible}) > 1:
        output['reasons'].append('Recent destination estimates conflict; available evidence does not establish source precedence.')
    else:
        eta = eligible[0][0]
        output['status'] = 'Recommended'
        output['arrival'] = eta.isoformat().replace('+00:00', 'Z')
        output['sourcesUsed'] = [{key: row.get(key, '') for key in ('source', 'value', 'received', 'scope', 'zone', 'scenarioId', 'reference')} for _, row in eligible]
        output['reasons'].append('Eligible recent final-destination estimates agree.' if len(eligible) > 1 else 'One eligible recent final-destination estimate is available; other source evidence is unavailable or ineligible.')
    return output
