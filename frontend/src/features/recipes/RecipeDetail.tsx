import { useState } from 'react'
import type { MealKind } from '../../shared/api/chat.ts'
import { ApiError } from '../../shared/api/client.ts'
import { addEntry } from '../../shared/api/diary.ts'
import { deleteRecipe, type Recipe } from '../../shared/api/recipes.ts'
import { Macros } from '../../shared/components/Macros.tsx'
import { MealSelect } from '../../shared/components/MealSelect.tsx'
import { BUTTON, HEADER_BUTTON, SECONDARY } from '../../shared/components/styles.ts'
import { toLocalDay } from '../../shared/utils/dates.ts'
import { formatGrams, formatKcal } from '../../shared/utils/format.ts'
import { MEALS } from '../../shared/utils/meals.ts'
import { Header } from '../../shared/components/Header.tsx'

const VIEWS = [
  ['per_serving', 'Por porción'],
  ['total', 'Receta completa'],
  ['per_100g', 'Por 100 g'],
] as const

interface Props {
  recipe: Recipe
  onBack: () => void
  onEdit: () => void
  onDeleted: () => void
}

export function RecipeDetail({ recipe, onBack, onEdit, onDeleted }: Props) {
  const [view, setView] = useState<(typeof VIEWS)[number][0]>('per_serving')
  const [meal, setMeal] = useState<MealKind | ''>('')
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)
  const values = recipe[view]

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setNote(null)
    try {
      await action()
    } catch (problem) {
      setNote(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
    } finally {
      setBusy(false)
    }
  }

  async function eat(chosen: MealKind) {
    await addEntry({
      day: toLocalDay(new Date()),
      meal: chosen,
      grams: Math.round((recipe.weight / recipe.servings) * 100) / 100,
      name: recipe.name,
      state: 'not_applicable',
      source: 'recipe',
      source_id: recipe.id,
      query: recipe.name,
    })
    setNote(`Anotada 1 porción en ${MEALS.find(([kind]) => kind === chosen)?.[1].toLowerCase()}.`)
  }

  return (
    <>
      <Header
        title={recipe.name}
        subtitle={`${recipe.servings} ${recipe.servings === 1 ? 'porción' : 'porciones'}, ${formatGrams(recipe.weight)} en total`}
      >
        <button className={HEADER_BUTTON} onClick={onBack}>
          Volver
        </button>
      </Header>

      <div className="min-[860px]:grid min-[860px]:grid-cols-2 min-[860px]:items-start min-[860px]:gap-x-3.5">
      <section className="mb-3.5 rounded-3xl border border-line bg-card p-4.5">
        <div className="mb-3 flex flex-wrap gap-2">
          {VIEWS.map(([key, label]) => (
            <button
              key={key}
              className={`rounded-full px-3.5 py-2 text-[13px] font-bold ${
                view === key ? 'bg-primary text-on-primary' : 'bg-soft text-primary'
              }`}
              aria-pressed={view === key}
              onClick={() => setView(key)}
            >
              {label}
            </button>
          ))}
        </div>
        <p className="display-type text-[30px] font-extrabold">{formatKcal(values.kcal)}</p>
        <Macros values={values} />
        <div className="mt-4 flex flex-col gap-3">
          <MealSelect value={meal} onChange={setMeal} />
          <button
            className={BUTTON}
            disabled={busy || !meal}
            onClick={() => meal && void run(() => eat(meal))}
          >
            Anotar 1 porción hoy
          </button>
        </div>
        {note && (
          <p className="mt-2 text-[13px] font-semibold" role="status">
            {note}
          </p>
        )}
      </section>

      <section className="mb-3.5 rounded-3xl border border-line bg-card p-4.5">
        <h2 className="mb-2 font-bold">Ingredientes</h2>
        <ul>
          {recipe.ingredients.map((item, index) => (
            <li key={index} className="flex justify-between gap-3 border-b border-line py-2">
              <span>
                {item.name}
                <span className="block text-[13px] text-mute">
                  {formatGrams(item.grams)}
                  {item.estimated && ' · Estimado'}
                </span>
              </span>
              <b className="whitespace-nowrap">{formatKcal(item.kcal)}</b>
            </li>
          ))}
        </ul>
      </section>
      </div>

      <div className="flex gap-2">
        <button className={SECONDARY} onClick={onEdit}>
          Editar
        </button>
        <button
          className={SECONDARY}
          disabled={busy}
          onClick={() =>
            confirming
              ? void run(async () => {
                  await deleteRecipe(recipe.id)
                  onDeleted()
                })
              : setConfirming(true)
          }
        >
          {confirming ? 'Sí, borrar la receta' : 'Borrar'}
        </button>
      </div>
    </>
  )
}
