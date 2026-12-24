/** Fecha y hora del dispositivo con su huso, como 2026-12-24T13:00:00-03:00. */
export function toLocalIso(date: Date): string {
  const offset = -date.getTimezoneOffset()
  const pad = (value: number) => String(Math.trunc(Math.abs(value))).padStart(2, '0')
  const local = new Date(date.getTime() + offset * 60_000).toISOString().slice(0, 19)
  return `${local}${offset < 0 ? '-' : '+'}${pad(offset / 60)}:${pad(offset % 60)}`
}

/** El día del dispositivo, como 2026-12-24. */
export function toLocalDay(date: Date): string {
  return toLocalIso(date).slice(0, 10)
}

/** "2026-12-22" como "martes, 22 de diciembre". */
export function formatDay(day: string): string {
  // A las 12 para que el huso no lo corra al día anterior
  const text = new Date(`${day}T12:00:00`).toLocaleDateString('es-AR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })
  return text.replace(',', '')
}
