import type { ChatMessage, Entry } from '../../shared/api/chat.ts'
import { Macros } from '../../shared/components/Macros.tsx'
import { formatGrams, formatKcal } from '../../shared/utils/format.ts'

const STATES = { raw: 'Crudo', cooked: 'Cocido' }

interface Props {
  message: ChatMessage
  changing: string | null
  onToggleState: (entry: Entry) => void
  onCorrect: (entry: Entry) => void
}

export function EntryList({ message, changing, onToggleState, onCorrect }: Props) {
  if (message.saved && message.entries.length === 0) {
    return <p className="mt-1.5 text-[13px] text-mute">Quitaste estos registros del día.</p>
  }
  return (
    <>
      <ul className="mt-2">
        {message.entries.map((entry) => (
          <li key={entry.id} className="border-t border-line py-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="block first-letter:uppercase">{entry.name}</span>
              <b className="display-type whitespace-nowrap">{formatKcal(entry.kcal)}</b>
            </div>
            <div className="my-1 flex items-center gap-2 text-[13px] text-mute">
              <span>{amountOf(entry)}</span>
              {entry.estimated && (
                <span className="rounded-[9px] bg-soft px-2.5 py-0.75 font-bold text-primary">
                  Estimado
                </span>
              )}
              {entry.state !== 'not_applicable' && (
                <button
                  className="min-h-7 rounded-[9px] bg-soft px-2.5 py-0.75 font-bold whitespace-nowrap text-primary"
                  disabled={changing !== null}
                  onClick={() => onToggleState(entry)}
                  aria-label={`${entry.name}: ${STATES[entry.state]}. Tocá para cambiar.`}
                >
                  {changing === entry.id ? 'Cambiando…' : STATES[entry.state]}
                </button>
              )}
            </div>
            <Macros values={entry} />
            <button
              className="mt-1.5 text-[13px] font-bold text-primary underline"
              onClick={() => onCorrect(entry)}
            >
              No es así, cargar a mano
            </button>
          </li>
        ))}
      </ul>
      {message.total && message.entries.length > 1 && (
        <div className="border-t border-line pt-2.5">
          <div className="flex items-center justify-between gap-2">
            <b>Total</b>
            <b className="display-type whitespace-nowrap">{formatKcal(message.total.kcal)}</b>
          </div>
          <Macros values={message.total} />
        </div>
      )}
    </>
  )
}

function amountOf(entry: Entry): string {
  const grams = formatGrams(entry.grams)
  return entry.amount_text ? `${entry.amount_text} (${grams})` : grams
}
