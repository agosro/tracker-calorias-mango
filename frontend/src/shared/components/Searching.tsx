import { Mango } from './Mango.tsx'

/** Se muestra mientras se consulta una base: algunas tardan varios segundos. */
export function Searching() {
  return (
    <div className="mt-3 flex items-center justify-center gap-3" role="status">
      <Mango state="thinking" animated />
      <span className="animate-pulse font-semibold text-mute">Buscando…</span>
    </div>
  )
}
