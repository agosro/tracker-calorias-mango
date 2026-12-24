import { useEffect, useState } from 'react'
import { ApiError } from '../../shared/api/client.ts'
import { editFood, getFoods, removeFood, setFavorite, type MyFood } from '../../shared/api/foods.ts'
import { Dialog } from '../../shared/components/Dialog.tsx'
import { LabelForm } from '../../shared/components/LabelForm.tsx'
import { Macros } from '../../shared/components/Macros.tsx'
import { FIELD, HEADER_ACTION, SECONDARY } from '../../shared/components/styles.ts'
import { formatKcal } from '../../shared/utils/format.ts'
import { NewFoodDialog } from './NewFoodDialog.tsx'
import { Header } from '../../shared/components/Header.tsx'

const STATES = { raw: ' · crudo', cooked: ' · cocido', not_applicable: '' }
const SOURCES: Record<string, string> = {
  estimate: ' · estimado',
  label: ' · del envase',
  off: ' · Open Food Facts',
}

export function FoodsScreen() {
  const [foods, setFoods] = useState<MyFood[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [onlyFavorites, setOnlyFavorites] = useState(false)
  const [adding, setAdding] = useState(false)
  const [open, setOpen] = useState<MyFood | null>(null)
  const [version, setVersion] = useState(0)

  const explain = (problem: unknown) =>
    setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')

  useEffect(() => {
    getFoods().then(setFoods).catch(explain)
  }, [version])

  const reload = () => {
    setAdding(false)
    setOpen(null)
    setError(null)
    setVersion((current) => current + 1)
  }

  const shown = (foods ?? []).filter(
    (food) =>
      (!onlyFavorites || food.favorite) &&
      food.name.toLowerCase().includes(query.trim().toLowerCase()),
  )

  return (
    <main className="mx-auto max-w-2xl px-4 py-4.5 min-[860px]:max-w-[1040px]">
      <Header title="Mis alimentos">
        <button className={HEADER_ACTION} onClick={() => setAdding(true)}>
          Agregar
        </button>
      </Header>
      <input
        className={`${FIELD} mb-3 min-[860px]:max-w-md`}
        type="search"
        aria-label="Buscar alimento"
        placeholder="Buscar en mis alimentos"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      <div className="mb-3 flex gap-2">
        {[false, true].map((favorites) => (
          <button
            key={String(favorites)}
            className={`rounded-full px-3.5 py-2 text-[13px] font-bold ${
              onlyFavorites === favorites ? 'bg-primary text-on-primary' : 'bg-soft text-primary'
            }`}
            aria-pressed={onlyFavorites === favorites}
            onClick={() => setOnlyFavorites(favorites)}
          >
            {favorites ? 'Favoritos' : 'Todos'}
          </button>
        ))}
      </div>
      {error && <p role="alert">{error}</p>}
      {foods && shown.length === 0 && (
        <p className="text-mute">
          {foods.length === 0
            ? 'Acá quedan los alimentos que vas usando.'
            : 'No hay alimentos con ese filtro.'}
        </p>
      )}
      <ul className="min-[860px]:grid min-[860px]:grid-cols-2 min-[860px]:gap-x-3.5 min-[1340px]:grid-cols-3">
        {shown.map((food) => (
          <li
            key={food.id}
            className="mb-3 flex items-start gap-2 rounded-3xl border border-line bg-card p-4.5"
          >
            <button className="min-w-0 flex-1 text-left" onClick={() => setOpen(food)}>
              <b className="block first-letter:uppercase">{food.name}</b>
              <span className="mb-1 block text-[13px] text-mute">
                {formatKcal(food.kcal)} cada 100 g{STATES[food.state]}
                {SOURCES[food.source]}
              </span>
              <Macros values={food} />
            </button>
            <button
              className="text-primary"
              aria-label={`Editar ${food.name}`}
              onClick={() => setOpen(food)}
            >
              <svg
                className="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"
                viewBox="0 0 24 24"
                aria-hidden="true"
              >
                <path d="M4 20h4L19 9l-4-4L4 16zM13 7l4 4" />
              </svg>
            </button>
            <button
              className="text-[22px] leading-none text-primary"
              aria-label={`Favorito: ${food.name}`}
              aria-pressed={food.favorite}
              onClick={() => void setFavorite(food.id, !food.favorite).then(reload, explain)}
            >
              {food.favorite ? '★' : '☆'}
            </button>
          </li>
        ))}
      </ul>
      {adding && <NewFoodDialog onSaved={reload} onClose={() => setAdding(false)} />}
      {open && (
        <Dialog title={open.name} onClose={() => setOpen(null)}>
          <LabelForm
            initial={{
              name: open.name,
              ...open.label,
              grams_per_unit: open.grams_per_unit,
            }}
            save={async (food) => {
              await editFood(open.id, food)
              reload()
            }}
            onCancel={() => setOpen(null)}
          />
          <div className="mt-3.5 flex justify-between gap-2">
            <button
              className={SECONDARY}
              onClick={() => void removeFood(open.id).then(reload, explain)}
            >
              Quitar de mis alimentos
            </button>
          </div>
        </Dialog>
      )}
    </main>
  )
}

