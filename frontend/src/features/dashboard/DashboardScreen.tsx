import { useEffect, useState } from 'react'
import { firstName } from '../../shared/api/auth.ts'
import type { Entry, MealKind } from '../../shared/api/chat.ts'
import { deleteEntry, type Day } from '../../shared/api/diary.ts'
import { formatDay } from '../../shared/utils/dates.ts'
import { MEALS } from '../../shared/utils/meals.ts'
import { GoalsForm } from '../../shared/components/GoalsForm.tsx'
import { AddDialog } from './AddDialog.tsx'
import { Dialog } from '../../shared/components/Dialog.tsx'
import { EditDialog } from './EditDialog.tsx'
import { EnergyCard } from './EnergyCard.tsx'
import { MacroCards } from './MacroCards.tsx'
import { MealCard } from './MealCard.tsx'
import { useDay } from './useDay.ts'
import { Header } from '../../shared/components/Header.tsx'
import { HEADER_ICON } from '../../shared/components/styles.ts'

interface Props {
  date: string
  isToday: boolean
  onHistory: () => void
  onToday: () => void
  /** Abre directo el cuadro de carga a mano. */
  startAdding: boolean
  onChat: () => void
  dark: boolean
  onToggleDark: () => void
  /** Cambiaron los registros: lo que muestran otras pantallas quedó viejo. */
  onChange: () => void
}

export function DashboardScreen(props: Props) {
  const { date, isToday, startAdding, onChat, onChange, onHistory, onToday, dark } = props
  const { day, error, setDay, reload } = useDay(date)
  const [adding, setAdding] = useState<MealKind | '' | null>(startAdding ? '' : null)
  const [editingGoals, setEditingGoals] = useState(false)
  const [editing, setEditing] = useState<{ entry: Entry; meal: MealKind } | null>(null)

  const [name, setName] = useState('')

  useEffect(() => {
    void firstName().then(setName)
  }, [])

  async function remove(entry: Entry) {
    try {
      saved(await deleteEntry(entry.id))
    } catch {
      // Puede que ya no esté: se vuelve a leer el día
      reload()
    }
  }

  function saved(updated: Day) {
    setDay(updated)
    setAdding(null)
    setEditing(null)
    onChange()
  }

  return (
    <main className="mx-auto max-w-[1040px] px-4 py-4.5 min-[1340px]:max-w-[1200px]">
      <Header
        title={isToday ? (name ? `Hola, ${name}` : 'Hola') : formatDay(date)}
        subtitle={
          isToday ? (
            'Así viene tu día'
          ) : (
            <button className="font-bold text-hero-ink underline" onClick={onToday}>
              Volver a hoy
            </button>
          )
        }
      >
        <button
          className={HEADER_ICON}
          aria-label="Ver el calendario"
          onClick={onHistory}
        >
          <svg
            className="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path d="M4 6h16v15H4zM4 10h16M8 3v4M16 3v4" />
          </svg>
        </button>
        <button
          className={HEADER_ICON}
          aria-label={dark ? 'Pasar a modo claro' : 'Pasar a modo oscuro'}
          onClick={props.onToggleDark}
        >
          <svg
            className="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path
              d={
                dark
                  ? 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.500 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5'
                  : 'M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z'
              }
            />
          </svg>
        </button>
      </Header>

      {error && (
        <p className="mb-3 font-semibold" role="alert">
          {error}{' '}
          <button className="underline" onClick={reload}>
            Reintentar
          </button>
        </p>
      )}
      {!day && !error && <p className="text-mute">Cargando…</p>}

      {day && (
        <div className="grid gap-4 min-[1080px]:grid-cols-[400px_1fr] min-[1080px]:items-start">
          <div className="flex flex-col gap-3.5 min-[1080px]:sticky min-[1080px]:top-30">
            <EnergyCard day={day} isToday={isToday} onEditGoals={() => setEditingGoals(true)} />
            <MacroCards day={day} />
          </div>
          <section
            className="flex flex-col gap-3.5 min-[1340px]:grid min-[1340px]:grid-cols-2 min-[1340px]:items-start"
            aria-label="Comidas del día"
          >
            <div className="col-span-full flex items-center justify-between gap-2">
              <h2 className="display-type text-[22px] font-extrabold">
                {isToday ? 'Comidas de hoy' : 'Comidas'}
              </h2>
              <button
                className="flex items-center gap-1.5 rounded-full bg-mango px-4.5 py-2.5 font-bold text-on-mango"
                onClick={onChat}
              >
                <svg
                  className="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"
                  viewBox="0 0 24 24"
                  aria-hidden="true"
                >
                  <path d="M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-6.4A8 8 0 1 1 21 12z" />
                </svg>
                Anotar
              </button>
            </div>
            {day.meals.map((meal) => (
              <MealCard
                key={meal.kind}
                kind={meal.kind}
                name={MEALS.find(([kind]) => kind === meal.kind)?.[1] ?? meal.kind}
                total={meal.total}
                entries={meal.entries}
                onAdd={() => setAdding(meal.kind)}
                onEdit={(entry) => setEditing({ entry, meal: meal.kind })}
                onDelete={(entry) => void remove(entry)}
              />
            ))}
          </section>
        </div>
      )}

      {adding !== null && (
        <AddDialog day={date} meal={adding} onSaved={saved} onClose={() => setAdding(null)} />
      )}
      {editingGoals && day && (
        <Dialog title="Objetivos diarios" onClose={() => setEditingGoals(false)}>
          <GoalsForm
            goals={day.goals}
            onSaved={() => {
              setEditingGoals(false)
              reload()
            }}
          />
        </Dialog>
      )}
      {editing && (
        <EditDialog
          {...editing}
          onSaved={saved}
          onFailed={() => {
            reload()
            onChange()
          }}
          onClose={() => setEditing(null)}
        />
      )}
    </main>
  )
}
