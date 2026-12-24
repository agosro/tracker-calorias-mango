import { useEffect, useState } from 'react'
import { ChatScreen } from '../features/chat/ChatScreen.tsx'
import { CalendarScreen } from '../features/dashboard/CalendarScreen.tsx'
import { FoodsScreen } from '../features/foods/FoodsScreen.tsx'
import { DashboardScreen } from '../features/dashboard/DashboardScreen.tsx'
import { RecipesScreen } from '../features/recipes/RecipesScreen.tsx'
import { SettingsScreen } from '../features/settings/SettingsScreen.tsx'
import { toLocalDay } from '../shared/utils/dates.ts'
import { lightTheme } from '../shared/utils/theme.ts'
import { NavBar, type Screen } from './NavBar.tsx'
import { useTheme } from './useTheme.ts'

export function App() {
  const [screen, setScreen] = useState<Screen | 'history'>('home')
  // El día elegido en el calendario; null es hoy
  const [date, setDate] = useState<string | null>(null)
  const [today, setToday] = useState(() => toLocalDay(new Date()))
  // Desde el chat se puede pedir la carga a mano, que vive en Inicio
  const [manual, setManual] = useState(false)
  // Cambia cuando se corrigen registros, para que el chat los vuelva a leer
  const [version, setVersion] = useState(0)
  const { theme, error, choose } = useTheme()

  // Al volver al chat se ve lo último; las demás pantallas, desde arriba
  useEffect(() => {
    window.scrollTo(0, screen === 'chat' ? document.body.scrollHeight : 0)
  }, [screen])

  function go(next: Screen | 'history', addByHand = false) {
    setManual(addByHand)
    setScreen(next)
    // Si la app quedó abierta, hoy puede ser otro día
    setToday(toLocalDay(new Date()))
  }

  // La barra de abajo siempre lleva a hoy: el día elegido no queda escondido
  function navigate(next: Screen) {
    setDate(null)
    go(next)
  }

  return (
    <div className="pb-(--nav-height) pl-(--nav-width)">
      {/* El chat queda montado para no perder lo escrito ni un envío en curso */}
      <div hidden={screen !== 'chat'}>
        <ChatScreen
          // Se vuelve a leer al corregir registros y al cambiar de día
          key={`${version}-${today}`}
          day={date}
          onToday={() => setDate(null)}
          onAddByHand={() => go('home', true)}
        />
      </div>
      {screen === 'home' && (
        <DashboardScreen
          key={date ?? today}
          date={date ?? today}
          isToday={date === null}
          onHistory={() => go('history')}
          onToday={() => navigate('home')}
          startAdding={manual}
          onChat={() => go('chat')}
          dark={theme === 'dark'}
          onToggleDark={() => void choose(theme === 'dark' ? lightTheme() : 'dark')}
          onChange={() => setVersion((current) => current + 1)}
        />
      )}
      {screen === 'history' && (
        <CalendarScreen
          today={today}
          selected={date ?? today}
          onSelect={(day) => {
            setDate(day === today ? null : day)
            go('home')
          }}
          onBack={() => go('home')}
        />
      )}
      {screen === 'recipes' && <RecipesScreen />}
      {screen === 'foods' && <FoodsScreen />}
      {screen === 'settings' && (
        <SettingsScreen theme={theme} error={error} onChoose={(next) => void choose(next)} />
      )}
      <NavBar current={screen === 'history' ? 'home' : screen} onChange={navigate} />
    </div>
  )
}
