import type { Shipment } from './types'
import type { Investigation, Recommendation, EtaAssessment, PocAssessment, HistoricalEvidence } from './investigationData'

export class ShipmentNotFound extends Error {}

async function request<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal, cache: 'no-store' })
  if (response.status === 404) throw new ShipmentNotFound()
  if (!response.ok) throw new Error('Shipment service unavailable')
  return response.json() as Promise<T>
}

export const fetchShipments = (signal: AbortSignal) => request<Shipment[]>('/api/shipments', signal)
export const fetchShipment = (id: string, signal: AbortSignal) => request<{ shipment: Shipment; investigation: Investigation; recommendation: Recommendation; etaAssessment: EtaAssessment; pocAssessment: PocAssessment; historicalEvidence: HistoricalEvidence }>(`/api/shipments/${encodeURIComponent(id)}`, signal)
