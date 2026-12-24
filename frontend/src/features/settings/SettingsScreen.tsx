import { useEffect, useState } from 'react'
import { isDemo, signInRequired, signOut } from '../../shared/api/auth.ts'
import type { Nutrition } from '../../shared/api/chat.ts'
import { getGoals, type Theme } from '../../shared/api/profile.ts'
import { GoalsForm } from '../../shared/components/GoalsForm.tsx'
import { Header } from '../../shared/components/Header.tsx'

const THEMES: [Theme, string][] = [
  ['cream', 'Crema'],
  ['green', 'Verde'],
  ['dark', 'Oscuro'],
]

interface Props {
  theme: Theme
  error: string | null
  onChoose: (theme: Theme) => void
}

export function SettingsScreen({ theme, error, onChoose }: Props) {
  const [goals, setGoals] = useState<Nutrition | null>(null)
  const [note, setNote] = useState<string | null>(null)

  useEffect(() => {
    getGoals()
      .then(setGoals)
      .catch(() => setNote('No pude leer tus objetivos.'))
  }, [])
  return (
    <main className="mx-auto max-w-2xl px-4 py-4.5 min-[860px]:max-w-[1040px]">
      <Header title="Ajustes" />
      <div className="min-[860px]:grid min-[860px]:grid-cols-2 min-[860px]:items-start min-[860px]:gap-x-3.5">
      <section className="mb-3.5 rounded-3xl border border-line bg-card p-4.5">
        <h2 className="mb-3 font-bold">Objetivos diarios</h2>
        {goals && <GoalsForm goals={goals} onSaved={() => setNote('Objetivos guardados.')} />}
        {note && (
          <p className="mt-2 text-[13px] font-semibold" role="status">
            {note}
          </p>
        )}
      </section>
      <section className="rounded-3xl border border-line bg-card p-4.5">
        <h2 className="font-bold">Colores</h2>
        <p className="text-[13px] text-mute">Se guarda en tu cuenta.</p>
        <div className="mt-3 grid grid-cols-3 gap-3">
          {THEMES.map(([id, name]) => (
            <button
              key={id}
              className={`rounded-2xl border-2 p-2 text-left ${
                theme === id ? 'border-primary' : 'border-line'
              }`}
              aria-pressed={theme === id}
              onClick={() => onChoose(id)}
            >
              {/* La muestra usa los colores de ese tema */}
              <span data-theme={id} className="block rounded-xl bg-bg p-2.5" aria-hidden="true">
                <span className="ml-auto block h-4 w-2/3 rounded-full bg-bubble" />
                <span className="mt-2 block h-7 w-4/5 rounded-lg border border-line bg-card" />
                <span className="mt-2 ml-auto block size-5 rounded-full bg-primary" />
              </span>
              <span className="mt-2 block font-semibold">{name}</span>
            </button>
          ))}
        </div>
        {error && (
          <p className="mt-3 text-[13px] font-semibold" role="alert">
            {error}
          </p>
        )}
      </section>
      </div>
      {signInRequired && (
        <button
          className="mt-3.5 rounded-full bg-soft px-4.5 py-2.5 font-bold text-primary"
          onClick={() => void signOut()}
        >
          {isDemo ? 'Salir de la demo' : 'Cerrar sesión'}
        </button>
      )}
    </main>
  )
}
