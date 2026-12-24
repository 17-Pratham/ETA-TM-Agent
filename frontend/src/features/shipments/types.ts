export type ArrivalStatus = 'On track' | 'Delayed' | 'Not assessed'
export interface Shipment {
  id: string; origin: string; destination: string; mode: string; carrier: string
  plannedEta: string; status: string; latestEta: string; etaSource: string
  etaReceived: string; etaFresh: boolean; arrivalStatus: string
}
