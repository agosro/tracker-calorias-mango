import { useEffect, useState, type ReactNode } from 'react'
import { LoginScreen } from '../features/auth/LoginScreen.tsx'
import {
  isDemo,
  signInAsGuest,
  signInRequired,
  signInWithGoogle,
  signOut,
  watchSession,
} from '../shared/api/auth.ts'
import { ApiError } from '../shared/api/client.ts'
import { startDemo } from '../shared/api/demo.ts'
import { getPreferences } from '../shared/api/profile.ts'

/** Muestra la app solo a quien entró. Quién puede entrar lo decide el backend (AD-4). */
export function AuthGate({ children }: { children: ReactNode }) {
  const [signedIn, setSignedIn] = useState<boolean | null>(signInRequired ? null : true)
  const [message, setMessage] = useState<string | null>(null)
  // En la demo la app espera a que estén cargados los datos de ejemplo
  const [ready, setReady] = useState(!isDemo)

  useEffect(() => watchSession(setSignedIn), [])

  useEffect(() => {
    if (!signInRequired || !signedIn) return
    const check = isDemo ? startDemo().then(() => setReady(true)) : getPreferences()
    check.catch((problem: unknown) => {
      // Otra cuenta: se la saca y se le explica por qué
      if (problem instanceof ApiError && problem.status === 403) {
        setMessage(problem.message)
        void signOut()
      } else if (isDemo) {
        setMessage('No pude preparar la demo. Probá de nuevo.')
        void signOut()
      }
    })
  }, [signedIn])

  async function signIn() {
    setMessage(null)
    setReady(!isDemo)
    const signedUp = isDemo ? await signInAsGuest() : await signInWithGoogle()
    if (!signedUp) setMessage('No pude abrir el ingreso. Probá de nuevo.')
  }

  if (signedIn === null || (signedIn && !ready)) return null
  if (signedIn) return children
  return <LoginScreen message={message} demo={isDemo} onSignIn={() => void signIn()} />
}
