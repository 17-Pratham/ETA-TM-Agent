export const displayMode = (mode: string) => ({ OCEAN: 'Ocean', AIR: 'Air', ROAD_FTL: 'Road · FTL', ROAD_LTL: 'Road · LTL', RAIL: 'Rail' }[mode] || mode || 'Not available')
export const modeIcon = (mode: string) => mode === 'OCEAN' ? 'ship' : mode.startsWith('ROAD') ? 'truck' : mode === 'AIR' ? 'plane' : mode === 'RAIL' ? 'train' : 'package'
export const displayStatus = (status: string) => status === '5 - Shipment start (in transit)' ? 'In transit' : status || 'Not available'
export function displayDate(value: string) {
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T00:00:00Z`) : new Date(value)
  return Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(date) : 'Not available'
}
