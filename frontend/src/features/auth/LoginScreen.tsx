import { Mango } from '../../shared/components/Mango.tsx'

interface Props {
  message: string | null
  onSignIn: () => void
}

export function LoginScreen({ message, onSignIn }: Props) {
  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col items-center justify-center gap-4 px-6 text-center">
      <Mango state={message ? 'alert' : 'idle'} animated />
      <h1 className="display-type text-[28px] font-extrabold">Tracker de calorías</h1>
      <p className="text-mute" role={message ? 'alert' : undefined}>
        {message ?? 'Entrá para ver tu día.'}
      </p>
      <button
        className="rounded-full bg-primary px-6 py-3 font-bold text-on-primary"
        onClick={onSignIn}
      >
        Entrar con Google
      </button>
    </main>
  )
}
