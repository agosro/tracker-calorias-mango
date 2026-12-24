import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Mango, type MangoState } from '../../shared/components/Mango.tsx'
import type { ChatMessage, Entry } from '../../shared/api/chat.ts'
import { Dialog } from '../../shared/components/Dialog.tsx'
import { LabelForm } from '../../shared/components/LabelForm.tsx'
import { formatDay, toLocalDay } from '../../shared/utils/dates.ts'
import { EntryList } from './EntryList.tsx'
import { QuickAnswers } from './QuickAnswers.tsx'
import { useChat } from './useChat.ts'
import { useRecorder } from './useRecorder.ts'
import { Header } from '../../shared/components/Header.tsx'
import { BUTTON, SECONDARY } from '../../shared/components/styles.ts'

const GREETING =
  '¡Hola! Soy Mango. Contame qué comiste y cuánto, por ejemplo: “Almorcé 150 g de pollo con 100 g de arroz”.'

// Los que entran en la caja en un celular angosto
const CHARS_PER_LINE = 22

interface Props {
  /** El día elegido en el calendario; null es hoy. */
  day: string | null
  onToday: () => void
  onAddByHand: () => void
}

export function ChatScreen({ day, onToday, onAddByHand }: Props) {
  const { messages, loading, sending, changing, error, send, toggleState, correct } = useChat(day)
  // El registro que está corrigiendo con sus propios datos
  const [fixing, setFixing] = useState<{ message: ChatMessage; entry: Entry } | null>(null)
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)
  // El texto dictado queda en la caja: se revisa y recién ahí se envía
  const recorder = useRecorder((heard) =>
    setText((current) => [current.trim(), heard].filter(Boolean).join(' ')),
  )

  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' })
  }, [messages.length, sending, error])

  async function submit(event: FormEvent) {
    event.preventDefault()
    const message = text.trim()
    if (!message || sending !== null) return
    setText('')
    if (!(await send(message))) setText(message)
  }

  return (
    <main className="mx-auto max-w-2xl px-4 pt-4.5 min-[860px]:max-w-3xl">
      <Header title="Contale a Mango" subtitle={`Hoy, ${formatDay(toLocalDay(new Date()))}`} />
      <div className="flex flex-col gap-3" role="log">
        {!loading && !error && messages.length === 0 && sending === null && (
          <FromMango state="idle" animated>
            {GREETING}
          </FromMango>
        )}
        {messages.map((message, index) =>
          message.role === 'user' ? (
            <FromMe key={message.id}>{message.text}</FromMe>
          ) : (
            <FromMango
              key={message.id}
              state={mangoStateOf(message)}
              // Solo se mueve el último, para no distraer
              animated={index === messages.length - 1 && sending === null && !error}
            >
              <p className="font-bold">{message.text}</p>
              {message.saved && (
                <EntryList
                  message={message}
                  changing={changing}
                  onToggleState={(entry) => void toggleState(message, entry)}
                  onCorrect={(entry) => setFixing({ message, entry })}
                />
              )}
              {(message.can_retry || message.offer_manual) && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {/* Solo en el último: reintentar uno viejo lo anotaría dos veces */}
                  {message.can_retry && index === messages.length - 1 && (
                    <button
                      className={BUTTON}
                      disabled={sending !== null}
                      onClick={() => void send(messages[index - 1].text)}
                    >
                      Reintentar
                    </button>
                  )}
                  {message.offer_manual && (
                    <button className={SECONDARY} onClick={onAddByHand}>
                      Cargar a mano
                    </button>
                  )}
                </div>
              )}
              {index === messages.length - 1 && (
                <QuickAnswers
                  message={message}
                  disabled={sending !== null}
                  onAnswer={(answer) => void send(answer)}
                />
              )}
            </FromMango>
          ),
        )}
        {sending !== null && (
          <>
            <FromMe>{sending}</FromMe>
            <FromMango state="thinking" animated>
              Buscando…
            </FromMango>
          </>
        )}
        {error && (
          <FromMango state="alert" animated>
            {error}
          </FromMango>
        )}
        {/* Deja lugar para la caja de texto, que queda fija abajo */}
        <div ref={end} className={day ? 'h-30' : 'h-19'} />
      </div>
      <form
        className="fixed right-0 bottom-(--nav-height) left-(--nav-width) bg-bg px-4 pt-2 pb-3"
        onSubmit={(event) => void submit(event)}
      >
        {day && (
          <p className="mx-auto mb-2 flex max-w-160 min-[860px]:max-w-184 items-center justify-between gap-2 rounded-2xl bg-soft px-4 py-2 text-[13px] font-semibold">
            Estás anotando en el {formatDay(day)}
            <button type="button" className="font-bold text-primary underline" onClick={onToday}>
              Volver a hoy
            </button>
          </p>
        )}
        {(recorder.status !== 'idle' || recorder.error) && (
          <p className="mx-auto mb-2 max-w-160 min-[860px]:max-w-184 text-[13px] font-semibold" role="status">
            {recorder.status === 'recording' && 'Te escucho… tocá el cuadrado para terminar.'}
            {recorder.status === 'writing' && 'Pasando a texto…'}
            {recorder.status === 'idle' && recorder.error}
          </p>
        )}
        <div className="mx-auto flex max-w-160 min-[860px]:max-w-184 items-end gap-2">
          {/* Con menos de 16 px, el iPhone agranda la página al escribir */}
          {/* Crece con el texto: lo dictado se tiene que poder leer entero antes de enviarlo */}
          <textarea
            className="min-w-0 flex-1 resize-none rounded-3xl border border-line bg-card px-4.5 py-2.5 text-[16px]"
            aria-label="Qué comiste"
            placeholder="Contame qué comiste…"
            autoComplete="off"
            maxLength={1000}
            rows={Math.min(4, Math.max(1, Math.ceil(text.length / CHARS_PER_LINE)))}
            value={text}
            onChange={(event) => setText(event.target.value)}
            // Enter envía, como en cualquier chat
            onKeyDown={(event) => {
              if (event.key !== 'Enter' || event.shiftKey) return
              event.preventDefault()
              event.currentTarget.form?.requestSubmit()
            }}
          />
          <button
            type="button"
            className={`grid size-11.5 flex-none place-items-center rounded-full ${
              recorder.status === 'recording'
                ? 'animate-pulse bg-primary text-on-primary'
                : 'bg-soft text-primary'
            }`}
            aria-label={recorder.status === 'recording' ? 'Terminar de grabar' : 'Hablar'}
            disabled={recorder.status === 'writing'}
            onClick={recorder.toggle}
          >
            <svg
              className="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path
                d={
                  recorder.status === 'recording'
                    ? 'M7 7h10v10H7z'
                    : 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3'
                }
              />
            </svg>
          </button>
          <button
            className="grid size-11.5 flex-none place-items-center rounded-full bg-primary text-on-primary"
            aria-label="Enviar" disabled={sending !== null || !text.trim()}>
            <svg
              className="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path d="M12 19V5M5 12l7-7 7 7" />
            </svg>
          </button>
        </div>
      </form>
      {fixing && (
        <Dialog title="Datos correctos" onClose={() => setFixing(null)}>
          {/* Arranca con lo detectado, para la cantidad que comió: se corrige o se copia la tabla */}
          <LabelForm
            initial={labelOf(fixing.entry)}
            eaten={Math.round(fixing.entry.grams * 10) / 10}
            save={async (food) => {
              await correct(fixing.message, fixing.entry, food)
              setFixing(null)
            }}
            onCancel={() => setFixing(null)}
          />
        </Dialog>
      )}
    </main>
  )
}

function FromMe({ children }: { children: ReactNode }) {
  return (
    <div className="max-w-[85%] self-end rounded-[20px_20px_4px_20px] bg-bubble px-4 py-2.75 wrap-anywhere text-on-bubble">
      {children}
    </div>
  )
}

function labelOf({ name, grams, kcal, protein, carbs, fat }: Entry) {
  const round = (value: number) => Math.round(value * 10) / 10
  return {
    name,
    per_grams: round(grams),
    kcal: round(kcal),
    protein: round(protein),
    carbs: round(carbs),
    fat: round(fat),
    grams_per_unit: null,
  }
}

/** Anotado, preguntando algo, saludando o sin poder anotar. */
function mangoStateOf(message: ChatMessage): MangoState {
  if (message.saved) return 'success'
  if (message.question) return 'thinking'
  return message.greeting ? 'idle' : 'alert'
}

interface FromMangoProps {
  state: MangoState
  animated: boolean
  children: ReactNode
}

function FromMango({ state, animated, children }: FromMangoProps) {
  return (
    <div className="flex items-end gap-2">
      <Mango state={state} animated={animated} />
      <div className="min-w-0 flex-1 rounded-[20px_20px_20px_4px] border border-line bg-card px-4.5 py-4 wrap-anywhere">
        {children}
      </div>
    </div>
  )
}
