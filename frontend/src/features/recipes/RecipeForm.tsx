import { useRef, useState, type FormEvent } from 'react'
import { ApiError } from '../../shared/api/client.ts'
import { deleteRecipe, saveRecipe, type Category, type Recipe } from '../../shared/api/recipes.ts'
import { BUTTON, FIELD, SECONDARY } from '../../shared/components/styles.ts'
import { RecipeProgress } from './RecipeProgress.tsx'

interface Props {
  /** La receta a editar; sin ella, es una nueva. */
  recipe?: Recipe
  onSaved: (recipe: Recipe) => void
  onCancel: () => void
}

export function RecipeForm({ recipe, onSaved, onCancel }: Props) {
  const [name, setName] = useState(recipe?.name ?? '')
  const [ingredients, setIngredients] = useState(recipe?.ingredients_text ?? '')
  const [servings, setServings] = useState(String(recipe?.servings ?? 4))
  const [weight, setWeight] = useState(String(recipe?.final_weight ?? ''))
  const [category, setCategory] = useState<Category>(recipe?.category ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const cancelled = useRef(false)

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    cancelled.current = false
    try {
      const saved = await saveRecipe(
        {
          name: name.trim(),
          ingredients_text: ingredients.trim(),
          servings: Number(servings),
          final_weight: weight ? Number(weight) : null,
          category,
        },
        recipe?.id,
      )
      // El pedido no se corta: si canceló una receta nueva, se borra al terminar
      if (cancelled.current) await deleteRecipe(saved.id)
      else onSaved(saved)
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
      setBusy(false)
    }
  }

  if (busy) {
    return (
      <>
        <p className="text-[13px] text-mute">
          {name.trim()} · {servings} porciones
        </p>
        <RecipeProgress />
        <div className="flex justify-end gap-2">
          {!recipe && (
            <button
              type="button"
              className={SECONDARY}
              onClick={() => {
                cancelled.current = true
                onCancel()
              }}
            >
              Cancelar
            </button>
          )}
          <button type="button" className={BUTTON} disabled>
            Guardando…
          </button>
        </div>
      </>
    )
  }

  return (
    <form className="flex flex-col gap-3" onSubmit={(event) => void save(event)}>
      <label className="block font-semibold">
        Nombre
        <input
          className={`${FIELD} mt-1 font-medium`}
          required
          minLength={2}
          maxLength={60}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <label className="block font-semibold">
        Ingredientes, con sus gramos
        <textarea
          className={`${FIELD} mt-1 font-medium`}
          required
          rows={4}
          maxLength={1500}
          placeholder="20 g de gelatina de frambuesa, 30 g de chía y 500 g de agua"
          value={ingredients}
          onChange={(event) => setIngredients(event.target.value)}
        />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="block font-semibold">
          Porciones
          <input
            className={`${FIELD} mt-1 font-medium`}
            type="number"
            inputMode="numeric"
            required
            min={1}
            max={50}
            value={servings}
            onChange={(event) => setServings(event.target.value)}
          />
        </label>
        <label className="block font-semibold">
          Peso final (g), opcional
          <input
            className={`${FIELD} mt-1 font-medium`}
            type="number"
            inputMode="decimal"
            min={1}
            max={50000}
            value={weight}
            onChange={(event) => setWeight(event.target.value)}
          />
        </label>
      </div>
      <label className="block font-semibold">
        Categoría
        <select
          className={`${FIELD} mt-1 font-medium`}
          value={category}
          onChange={(event) => setCategory(event.target.value as Category)}
        >
          <option value="">Ninguna</option>
          <option value="postres">Postres</option>
          <option value="desayunos">Desayunos</option>
        </select>
      </label>
      {error && (
        <p className="text-[13px] font-semibold" role="alert">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button type="button" className={SECONDARY} onClick={onCancel}>
          Cancelar
        </button>
        <button className={BUTTON}>
          Guardar receta
        </button>
      </div>
    </form>
  )
}
