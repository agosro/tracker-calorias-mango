/** Supabase se usa solo para ingresar (AD-3). Los datos pasan siempre por el backend. */
import { createClient, type Session } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL as string | undefined
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined
const client = url && key ? createClient(url, key, { auth: { flowType: 'pkce' } }) : null

/** Sin las claves en frontend/.env no se pide ingresar. */
export const signInRequired = client !== null

/** La versión de demostración: se entra como invitado, sin cuenta. */
export const isDemo = import.meta.env.VITE_DEMO === 'true'

export async function accessToken(): Promise<string | null> {
  const { data } = (await client?.auth.getSession()) ?? { data: { session: null } }
  return data.session?.access_token ?? null
}

/** Avisa si hay alguien adentro, al abrir y cada vez que cambia. */
export function watchSession(onChange: (signedIn: boolean) => void): () => void {
  if (!client) return () => {}
  const { data } = client.auth.onAuthStateChange((_, session: Session | null) =>
    onChange(session !== null),
  )
  return () => data.subscription.unsubscribe()
}

export async function signInWithGoogle(): Promise<boolean> {
  const result = await client?.auth.signInWithOAuth({
    provider: 'google',
    options: { redirectTo: window.location.origin },
  })
  return !result?.error
}

export async function signInAsGuest(): Promise<boolean> {
  const result = await client?.auth.signInAnonymously()
  return !!result && !result.error
}

export async function signOut() {
  await client?.auth.signOut()
}

/** El nombre de pila de la cuenta de Google, para saludar. */
export async function firstName(): Promise<string> {
  const { data } = (await client?.auth.getSession()) ?? { data: { session: null } }
  const name: unknown = data.session?.user.user_metadata.full_name
  return typeof name === 'string' ? name.split(' ')[0] : ''
}
