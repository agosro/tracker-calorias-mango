import { useState, type FormEvent } from 'react'
import { ApiError } from '../../shared/api/client.ts'
import { addLabelFood, searchBrands, type LabelFood } from '../../shared/api/foods.ts'
import { Dialog } from '../../shared/components/Dialog.tsx'
import { LabelForm } from '../../shared/components/LabelForm.tsx'
import { Searching } from '../../shared/components/Searching.tsx'
import { BUTTON, FIELD, SECONDARY } from '../../shared/components/styles.ts'
import { formatKcal } from '../../shared/utils/format.ts'

interface Props {
  onSaved: () => void
  onClose: () => void
}

export function NewFoodDialog({ onSaved, onClose }: Props) {
  const [text, setText] = useState('')
  const [found, setFound] = useState<LabelFood[] | null>(null)
  // null: buscando. 'empty': a mano. Un producto: revisándolo antes de guardar
  const [form, setForm] = useState<LabelFood | 'empty' | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function search(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setFound(null)
    try {
      setFound(await searchBrands(text.trim()))
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
    } finally {
      setBusy(false)
    }
  }

  if (form) {
    return (
      <Dialog title={form === 'empty' ? 'Datos del envase' : 'Revisá los datos'} onClose={onClose}>
        <LabelForm
          initial={form === 'empty' ? undefined : form}
          save={async (food) => {
            await addLabelFood(food)
            onSaved()
          }}
          onCancel={() => setForm(null)}
        />
      </Dialog>
    )
  }

  return (
    <Dialog title="Agregar alimento" onClose={onClose}>
      <button className={`${BUTTON} w-full`} onClick={() => setForm('empty')}>
        Cargar la tabla nutricional a mano
      </button>
      <p className="my-3 text-center text-[13px] text-mute">o buscá un producto de marca</p>
      <form className="flex gap-2" onSubmit={(event) => void search(event)}>
        <input
          className={FIELD}
          type="search"
          aria-label="Producto de marca"
          placeholder="Buscar producto de marca…"
          minLength={2}
          maxLength={100}
          required
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <button className={SECONDARY} disabled={busy}>
          Buscar
        </button>
      </form>
      <p className="mt-1.5 text-[13px] text-mute">Los datos son de Open Food Facts.</p>
      {error && (
        <p className="mt-2 text-[13px] font-semibold" role="alert">
          {error}
        </p>
      )}
      {busy && <Searching />}
      {found?.length === 0 && <p className="mt-3">No encontré nada con ese nombre.</p>}
      {found && found.length > 0 && (
        <ul className="mt-3 max-h-52 overflow-auto">
          {found.map((food, index) => (
            <li key={index} className="border-t border-line py-1">
              <button className="w-full px-2.5 py-1.5 text-left" onClick={() => setForm(food)}>
                <span className="block">{food.name}</span>
                <span className="block text-[13px] text-mute">
                  {formatKcal(food.kcal)} cada 100 g
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3.5 flex justify-end">
        <button className={SECONDARY} onClick={onClose}>
          Cancelar
        </button>
      </div>
    </Dialog>
  )
}
