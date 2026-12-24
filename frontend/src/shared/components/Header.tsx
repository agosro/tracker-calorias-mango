import type { ReactNode } from 'react'

interface Props {
  title: string
  /** La línea de abajo del título. */
  subtitle?: ReactNode
  /** Los botones de la derecha. */
  children?: ReactNode
}

/** La banda de color de arriba de cada pantalla. Sale del margen del contenido. */
export function Header({ title, subtitle, children }: Props) {
  return (
    <header className="sticky top-0 z-10 -mx-4 -mt-4.5 mb-4.5 flex items-center gap-2 rounded-b-3xl bg-hero px-5 pt-5 pb-4.5 text-hero-ink min-[860px]:px-8 min-[860px]:py-6">
      <div className="min-w-0 flex-1">
        <h1 className="text-[22px] leading-tight font-bold tracking-tight first-letter:uppercase min-[860px]:text-[28px]">
          {title}
        </h1>
        {subtitle && <div className="mt-0.5 text-[13px] text-hero-mute">{subtitle}</div>}
      </div>
      {children}
    </header>
  )
}
