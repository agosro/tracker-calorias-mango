import type { ChatMessage, MealKind } from '../../shared/api/chat.ts'

const MEALS: [MealKind, string][] = [
  ['breakfast', 'Desayuno'],
  ['lunch', 'Almuerzo'],
  ['merienda', 'Merienda'],
  ['dinner', 'Cena'],
  ['snack', 'Snack'],
]
const GRAMS = ['30 g', '60 g', '100 g']

interface Props {
  message: ChatMessage
  disabled: boolean
  onAnswer: (text: string) => void
}

export function QuickAnswers({ message, disabled, onAnswer }: Props) {
  const answers = answersFor(message)
  if (answers.length === 0) return null
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      {answers.map(({ text, suggested }) => (
        <button
          key={text}
          className={`rounded-full border px-3.5 py-2.25 text-[13px] font-semibold ${
            suggested ? 'border-primary bg-primary text-on-primary' : 'border-line bg-card'
          }`}
          disabled={disabled}
          onClick={() => onAnswer(text)}
        >
          {text}
        </button>
      ))}
    </div>
  )
}

function answersFor(message: ChatMessage): { text: string; suggested?: boolean }[] {
  if (message.question === 'meal') {
    return MEALS.map(([kind, text]) => ({ text, suggested: kind === message.suggested_meal }))
  }
  if (message.question === 'save') {
    return [{ text: 'Sí, guardalo', suggested: true }, { text: 'No' }]
  }
  // Con más de un alimento sin cantidad, un solo número sería ambiguo
  return message.missing_amounts === 1 ? GRAMS.map((text) => ({ text })) : []
}
