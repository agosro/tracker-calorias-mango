import { useState } from 'react'
import type { Entry, MealKind, Nutrition } from '../../shared/api/chat.ts'
import { Macros } from '../../shared/components/Macros.tsx'
import { formatGrams, formatKcal } from '../../shared/utils/format.ts'
import { MEAL_DOTS } from './mealColors.ts'

const STATES = { raw: ' · crudo', cooked: ' · cocido', not_applicable: '' }
const ICON_BUTTON = 'grid size-9 flex-none place-items-center rounded-xl text-mute hover:bg-soft'
const ICON = 'size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]'

interface Props {
  kind: MealKind
  name: string
  total: Nutrition
  entries: Entry[]
  onAdd: () => void
  onEdit: (entry: Entry) => void
  onDelete: (entry: Entry) => void
}

export function MealCard({ kind, name, total, entries, onAdd, onEdit, onDelete }: Props) {
  // Borrar pide un segundo toque: no hay forma de deshacerlo
  const [confirming, setConfirming] = useState<string | null>(null)

  return (
    <article className="rounded-3xl bg-card p-4.5">
      <div className="mb-1 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className={`size-3 rounded-[4px] ${MEAL_DOTS[kind]}`} aria-hidden="true" />
          <h3 className="display-type text-[17px] font-extrabold">{name}</h3>
        </div>
        <div className="flex items-center gap-2">
          <b>{formatKcal(total.kcal)}</b>
          <button className={ICON_BUTTON} aria-label={`Agregar en ${name}`} onClick={onAdd}>
            <svg className={ICON} viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 5v14M5 12h14" />
            </svg>
          </button>
        </div>
      </div>
      {entries.length === 0 ? (
        <p className="text-[13px] text-mute">Nada anotado todavía.</p>
      ) : (
        <>
          <ul>
            {entries.map((entry) => (
              <li key={entry.id} className="flex items-center gap-2 border-t border-line py-2">
                <button
                  className="flex min-w-0 flex-1 items-center justify-between gap-2 text-left"
                  aria-label={`Corregir ${entry.name}`}
                  onClick={() => onEdit(entry)}
                >
                  <span className="min-w-0">
                    <b className="block first-letter:uppercase">{entry.name}</b>
                    <span className="block text-[13px] text-mute">
                      {entry.amount_text && `${entry.amount_text} · `}
                      {formatGrams(entry.grams)}
                      {STATES[entry.state]}
                      {entry.estimated && ' · estimado'}
                    </span>
                  </span>
                  <span className="text-[13px] whitespace-nowrap text-mute">
                    {formatKcal(entry.kcal)}
                  </span>
                </button>
                {confirming === entry.id ? (
                  <button
                    className="rounded-full bg-soft px-3 py-1.5 text-[13px] font-bold text-primary"
                    onClick={() => onDelete(entry)}
                    onBlur={() => setConfirming(null)}
                    autoFocus
                  >
                    Borrar
                  </button>
                ) : (
                  <button
                    className={ICON_BUTTON}
                    aria-label={`Eliminar ${entry.name}`}
                    onClick={() => setConfirming(entry.id)}
                  >
                    <svg className={ICON} viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5" />
                    </svg>
                  </button>
                )}
              </li>
            ))}
          </ul>
          <div className="border-t border-line pt-2">
            <Macros values={total} />
          </div>
        </>
      )}
    </article>
  )
}
