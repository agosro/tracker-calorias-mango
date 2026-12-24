import { useEffect, useState } from 'react'
import { ApiError } from '../../shared/api/client.ts'
import { getMonth, type Month } from '../../shared/api/diary.ts'
import { formatDay } from '../../shared/utils/dates.ts'
import { HEADER_BUTTON, SECONDARY } from '../../shared/components/styles.ts'
import { Header } from '../../shared/components/Header.tsx'

const WEEKDAYS = ['Lu', 'Ma', 'Mi', 'Ju', 'Vi', 'Sá', 'Do']
const pad = (value: number) => String(value).padStart(2, '0')

interface Props {
  today: string
  selected: string
  onSelect: (day: string) => void
  onBack: () => void
}

export function CalendarScreen({ today, selected, onSelect, onBack }: Props) {
  // Meses corridos desde el año 0, para avanzar y retroceder sin cuentas de fechas
  const [index, setIndex] = useState(
    () => Number(selected.slice(0, 4)) * 12 + Number(selected.slice(5, 7)) - 1,
  )
  const year = Math.floor(index / 12)
  const month = (index % 12) + 1
  const prefix = `${year}-${pad(month)}`
  const [loaded, setLoaded] = useState<{ prefix: string; data: Month } | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let current = true
    getMonth(year, month)
      .then((data) => {
        if (!current) return
        setLoaded({ prefix: `${year}-${pad(month)}`, data })
        setError(null)
      })
      .catch((problem: unknown) => {
        if (current) setError(problem instanceof ApiError ? problem.message : 'No pude leer el mes.')
      })
    return () => {
      current = false
    }
  }, [year, month])

  const data = loaded?.prefix === prefix ? loaded.data : null
  const length = new Date(year, month, 0).getDate()
  // La semana empieza el lunes
  const blanks = (new Date(year, month - 1, 1).getDay() + 6) % 7
  const title = new Date(year, month - 1, 1).toLocaleDateString('es-AR', {
    month: 'long',
    year: 'numeric',
  })

  return (
    <main className="mx-auto max-w-2xl px-4 py-4.5">
      <Header title="Historial" subtitle="Tocá un día para verlo o completarlo">
        <button className={HEADER_BUTTON} onClick={onBack}>
          Volver
        </button>
      </Header>

      {error && (
        <p className="mb-3 font-semibold" role="alert">
          {error}
        </p>
      )}

      <section className="rounded-3xl border border-line bg-card p-4.5">
        <div className="flex items-center justify-between gap-2">
          <button className={SECONDARY} aria-label="Mes anterior" onClick={() => setIndex(index - 1)}>
            ‹
          </button>
          <h2 className="display-type text-[18px] font-extrabold first-letter:uppercase">{title}</h2>
          <button
            className={`${SECONDARY} disabled:opacity-40`}
            aria-label="Mes siguiente"
            disabled={prefix >= today.slice(0, 7)}
            onClick={() => setIndex(index + 1)}
          >
            ›
          </button>
        </div>

        <div className="mt-3 grid grid-cols-7 justify-items-center gap-y-1.5 min-[860px]:gap-y-3">
          {WEEKDAYS.map((name) => (
            <span key={name} className="text-[12px] font-bold text-mute">
              {name}
            </span>
          ))}
          {Array.from({ length: blanks }, (_, blank) => (
            <span key={`blank-${blank}`} />
          ))}
          {Array.from({ length }, (_, position) => {
            const day = `${prefix}-${pad(position + 1)}`
            const record = data?.days.find((item) => item.day === day)
            const note = record && (record.complete ? ', completo' : ', con registros')
            return (
              <button
                key={day}
                className={`flex size-10 flex-col items-center justify-center rounded-full font-semibold disabled:opacity-35 min-[860px]:size-13 ${
                  record?.complete ? 'bg-primary text-on-primary' : record ? 'bg-soft' : ''
                } ${day === today ? 'border-2 border-primary' : ''}`}
                aria-label={`${formatDay(day)}${note ?? ''}`}
                aria-current={day === today ? 'date' : undefined}
                disabled={day > today}
                onClick={() => onSelect(day)}
              >
                {position + 1}
              </button>
            )
          })}
        </div>

        <ul className="mt-4 flex flex-wrap justify-center gap-x-4 gap-y-1 text-[13px] text-mute">
          <li className="flex items-center gap-1.5">
            <span className="size-3 rounded-full bg-soft" aria-hidden="true" />
            Con registros
          </li>
          <li className="flex items-center gap-1.5">
            <span className="size-3 rounded-full bg-primary" aria-hidden="true" />
            Completo (las 4 comidas)
          </li>
        </ul>
        {data && (
          <p className="mt-3 text-center font-semibold">
            Días completos este mes: {data.complete_days}
          </p>
        )}
      </section>
    </main>
  )
}
