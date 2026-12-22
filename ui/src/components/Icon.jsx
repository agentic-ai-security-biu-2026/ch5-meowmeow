const PATHS = {
  arrow: 'M5 12h14M13 6l6 6-6 6',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  spark: 'M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6',
  down: 'M12 5v14M6 13l6 6 6-6',
  plane: 'M2.5 19h19M3.8 14.1l3.4 1 4.6-1.3L8 6.5l2-.6 6.3 6 4-1.1a1.8 1.8 0 0 1 1 3.4L6.8 18.2 2.6 13.8l1.6-.4z',
  pencil: 'M4 20h4L19 9l-4-4L4 16zM13 7l4 4',
  swap: 'M7 7h12l-3-3M17 17H5l3 3',
  calendar: 'M4 6h16v14H4zM4 10h16M8 3v4M16 3v4',
  x: 'M6 6l12 12M18 6L6 18',
  bolt: 'M13 3L5 13h6l-1 8 8-10h-6z',
  lock: 'M6 11V7a6 6 0 1 1 12 0v4M5 11h14v10H5z',
  user: 'M20 21a8 8 0 1 0-16 0M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
  back: 'M19 12H5M11 6l-6 6 6 6',
  info: 'M12 8h.01M11 12h1v5h1M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z',
}

export default function Icon({ name, className = 'h-4 w-4', strokeWidth = 1.9 }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  )
}
