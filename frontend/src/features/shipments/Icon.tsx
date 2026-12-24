import type { SVGProps } from 'react'

const paths: Record<string, string> = {
  truck: 'M3 6h11v10H3z M14 10h4l3 3v3h-7z M7 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M18 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z',
  ship: 'M4 15l2-6h12l2 6-2 3H6z M9 9V5h6v4 M3 20c2-2 4 2 6 0s4 2 6 0 4 2 6 0',
  plane: 'M2 13l8-2 3-8 2 1-1 7 6 2 2 2-9-1-3 5-2-1 1-5z',
  train: 'M6 17V5a3 3 0 0 1 3-3h6a3 3 0 0 1 3 3v12z M6 10h12 M8 21l2-4 M16 21l-2-4 M9 14h.01 M15 14h.01',
  package: 'M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10',
  check: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M8 12l3 3 5-6',
  alert: 'M12 3L2 21h20z M12 9v5 M12 18h.01',
  info: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 11v5 M12 8h.01',
  sparkle: 'M12 2l2.5 6.5L21 11l-6.5 2.5L12 20l-2.5-6.5L3 11l6.5-2.5z M19 17v4 M17 19h4',
  message: 'M4 5h16v12H9l-5 4z',
  users: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M17 11a4 4 0 0 0 0-8 M20 21v-2a4 4 0 0 0-3-3.87',
  clock: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 6v6l4 2',
  home: 'M3 10l9-7 9 7 M5 9v11h14V9 M9 20v-6h6v6',
  menu: 'M3 6h18 M3 12h18 M3 18h18',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0',
  search: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M16 16l5 5',
  filter: 'M4 5h16l-6.5 7.5V19l-3 1v-7.5z',
  arrow: 'M5 12h14 M13 6l6 6-6 6',
}
export default function Icon({ name, ...props }: { name: string } & SVGProps<SVGSVGElement>) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}><path d={paths[name] || paths.package} /></svg>
}
