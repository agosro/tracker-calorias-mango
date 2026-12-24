import { useEffect, useState } from 'react'
import { ApiError } from '../../shared/api/client.ts'
import { getRecipes, type Recipe } from '../../shared/api/recipes.ts'
import { Dialog } from '../../shared/components/Dialog.tsx'
import { Macros } from '../../shared/components/Macros.tsx'
import { FIELD, HEADER_ACTION } from '../../shared/components/styles.ts'
import { formatKcal } from '../../shared/utils/format.ts'
import { RecipeDetail } from './RecipeDetail.tsx'
import { RecipeForm } from './RecipeForm.tsx'
import { Header } from '../../shared/components/Header.tsx'

const FILTERS: [string, string, (recipe: Recipe) => boolean][] = [
  ['all', 'Todas', () => true],
  ['postres', 'Postres', (recipe) => recipe.category === 'postres'],
  ['protein', 'Altas en proteína', (recipe) => recipe.high_protein],
  ['desayunos', 'Desayunos', (recipe) => recipe.category === 'desayunos'],
]

export function RecipesScreen() {
  const [recipes, setRecipes] = useState<Recipe[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [openId, setOpenId] = useState<string | null>(null)
  // null: sin formulario. 'new': receta nueva. Una receta: la está editando
  const [editing, setEditing] = useState<Recipe | 'new' | null>(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    getRecipes()
      .then(setRecipes)
      .catch((problem: unknown) =>
        setError(problem instanceof ApiError ? problem.message : 'No pude leer tus recetas.'),
      )
  }, [version])

  const reload = () => setVersion((current) => current + 1)
  const open = recipes?.find((recipe) => recipe.id === openId)
  const matches = FILTERS.find(([key]) => key === filter)?.[2] ?? (() => true)
  const shown = (recipes ?? []).filter(
    (recipe) => matches(recipe) && recipe.name.toLowerCase().includes(query.trim().toLowerCase()),
  )

  return (
    <main className="mx-auto max-w-2xl px-4 py-4.5 min-[860px]:max-w-[1040px]">
      {open ? (
        <RecipeDetail
          key={open.id}
          recipe={open}
          onBack={() => setOpenId(null)}
          onEdit={() => setEditing(open)}
          onDeleted={() => {
            setOpenId(null)
            reload()
          }}
        />
      ) : (
        <>
          <Header title="Mis recetas">
            <button className={HEADER_ACTION} onClick={() => setEditing('new')}>
              Crear
            </button>
          </Header>
          <input
            className={`${FIELD} mb-3 min-[860px]:max-w-md`}
            type="search"
            aria-label="Buscar receta"
            placeholder="Buscar en mis recetas"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <div className="mb-3 flex flex-wrap gap-2">
            {FILTERS.map(([key, label]) => (
              <button
                key={key}
                className={`rounded-full px-3.5 py-2 text-[13px] font-bold ${
                  filter === key ? 'bg-primary text-on-primary' : 'bg-soft text-primary'
                }`}
                aria-pressed={filter === key}
                onClick={() => setFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>
          {error && <p role="alert">{error}</p>}
          {recipes && shown.length === 0 && (
            <p className="text-mute">
              {recipes.length === 0
                ? 'Todavía no tenés recetas. Creá la primera.'
                : 'No hay recetas con ese filtro.'}
            </p>
          )}
          <div className="min-[860px]:grid min-[860px]:grid-cols-2 min-[860px]:gap-x-3.5 min-[1340px]:grid-cols-3">
          {shown.map((recipe) => (
            <button
              key={recipe.id}
              className="mb-3 block w-full rounded-3xl border border-line bg-card p-4.5 text-left min-[860px]:hover:border-primary"
              onClick={() => setOpenId(recipe.id)}
            >
              <span className="mb-1 flex justify-between gap-3">
                <b>{recipe.name}</b>
                <b className="whitespace-nowrap">{formatKcal(recipe.per_serving.kcal)}</b>
              </span>
              <span className="mb-1 block text-[13px] text-mute">Por porción</span>
              <Macros values={recipe.per_serving} />
            </button>
          ))}
          </div>
        </>
      )}
      {editing && (
        <Dialog
          title={editing === 'new' ? 'Nueva receta' : 'Editar receta'}
          onClose={() => setEditing(null)}
        >
          <RecipeForm
            recipe={editing === 'new' ? undefined : editing}
            onCancel={() => setEditing(null)}
            onSaved={(saved) => {
              setEditing(null)
              setOpenId(saved.id)
              reload()
            }}
          />
        </Dialog>
      )}
    </main>
  )
}
