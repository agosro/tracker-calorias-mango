import { useEffect, useState, type ReactNode } from 'react'
import { LoginScreen } from '../features/auth/LoginScreen.tsx'
import { signInRequired, signInWithGoogle, signOut, watchSession } from '../shared/api/auth.ts'
import { ApiError } from '../shared/api/client.ts'
import { getPreferences } from '../shared/api/profile.ts'

/** Muestra la app solo a quien entró. Quién puede entrar lo decide el backend (AD-4). */
export function AuthGate({ children }: { children: ReactNode }) {
  const [signedIn, setSignedIn] = useState<boolean | null>(signInRequired ? null : true)
  const [message, setMessage] = useState<string | null>(null)

  useEffect(() => watchSession(setSignedIn), [])

  useEffect(() => {
    if (!signInRequired || !signedIn) return
    getPreferences().catch((problem: unknown) => {
      // Otra cuenta: se la saca y se le explica por qué
      if (problem instanceof ApiError && problem.status === 403) {
        setMessage(problem.message)
        void signOut()
      }
    })
  }, [signedIn])

  async function signIn() {
    setMessage(null)
    if (!(await signInWithGoogle())) setMessage('No pude abrir el ingreso. Probá de nuevo.')
  }

  if (signedIn === null) return null
  return signedIn ? children : <LoginScreen message={message} onSignIn={() => void signIn()} />
}
