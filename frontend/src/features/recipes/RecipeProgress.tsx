import { useEffect, useState } from 'react'
import { Mango } from '../../shared/components/Mango.tsx'

// El backend responde de una vez: el avance es una guía, que se frena antes del final
const LIMIT = 95
const STEPS: [number, string][] = [
  [0, 'Leyendo los ingredientes…'],
  [30, 'Buscando cada alimento…'],
  [60, 'Balanceando proteínas, carbos y grasas…'],
  [85, 'Guardando la receta…'],
]

export function RecipeProgress() {
  const [percent, setPercent] = useState(5)

  useEffect(() => {
    const timer = setInterval(() => setPercent((now) => now + (LIMIT - now) * 0.04), 300)
    return () => clearInterval(timer)
  }, [])

  const shown = Math.round(percent)
  const step = STEPS.findLast(([from]) => shown >= from)?.[1]
  return (
    <div className="my-5">
      {/* El gatito camina sobre la barra, al paso del avance */}
      <div
        className="flex w-max transition-[margin] duration-300 ease-linear"
        style={{ marginLeft: `calc((100% - 5.75rem) * ${shown / 100})` }}
      >
        <Mango state="walk" animated large />
      </div>
      <div
        className="h-3 overflow-hidden rounded-full bg-soft"
        role="progressbar"
        aria-label="Creando la receta"
        aria-valuenow={shown}
      >
        <div
          className="h-full rounded-full bg-primary transition-[width] duration-300 ease-linear"
          style={{ width: `${shown}%` }}
        />
      </div>
      <p className="mt-2 flex justify-between gap-3 text-[13px]">
        <span aria-live="polite">{step}</span>
        <span className="font-bold">{shown}%</span>
      </p>
    </div>
  )
}
