export type Screen = 'home' | 'chat' | 'recipes' | 'foods' | 'settings'

const ITEMS: [Screen, string, string][] = [
  ['home', 'Inicio', 'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10'],
  ['chat', 'Chat', 'M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-6.4A8 8 0 1 1 21 12z'],
  [
    'recipes',
    'Recetas',
    'M4 19.5A2.5 2.5 0 0 1 6.500 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z',
  ],
  ['foods', 'Alimentos', 'M5 19c0-9 6-14 15-14 0 9-5 15-14 15M5 19l8-8'],
  [
    'settings',
    'Ajustes',
    'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2',
  ],
]

interface Props {
  current: Screen
  onChange: (screen: Screen) => void
}

export function NavBar({ current, onChange }: Props) {
  return (
    <nav
      aria-label="Principal"
      className="fixed inset-x-0 bottom-0 z-10 grid h-(--nav-height) grid-cols-5 border-t border-line bg-card p-1.5 pb-[calc(6px+var(--nav-inset))] min-[860px]:top-0 min-[860px]:right-auto min-[860px]:flex min-[860px]:h-auto min-[860px]:w-(--nav-width) min-[860px]:flex-col min-[860px]:gap-1.5 min-[860px]:border-t-0 min-[860px]:border-r min-[860px]:p-4"
    >
      <p className="hidden items-center gap-2.5 px-2 pt-1 pb-4 min-[860px]:flex">
        <img src="/icon-64.png" alt="" className="size-9 rounded-xl" />
        <span className="display-type text-[17px] font-extrabold">Tracker</span>
      </p>
      {ITEMS.map(([screen, label, icon]) => (
        <button
          key={screen}
          className={`flex flex-col items-center justify-center gap-0.5 rounded-2xl text-[11px] font-semibold min-[860px]:flex-row min-[860px]:justify-start min-[860px]:gap-3 min-[860px]:px-3.5 min-[860px]:py-3 min-[860px]:text-[15px] ${
            current === screen ? 'bg-soft' : 'text-mute min-[860px]:hover:bg-bg'
          }`}
          aria-current={current === screen ? 'page' : undefined}
          onClick={() => onChange(screen)}
        >
          <svg
            className="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path d={icon} />
          </svg>
          {label}
        </button>
      ))}
    </nav>
  )
}
