import { FIELD } from '../../shared/components/styles.ts'

interface Props {
  value: string
  onChange: (amount: string) => void
  label?: string
}

export function GramsField({ value, onChange, label = 'Cantidad en gramos' }: Props) {
  return (
    <label className="block font-semibold">
      {label}
      <input
        className={`${FIELD} mt-1 font-medium`}
        type="number"
        inputMode="decimal"
        min="0.1"
        max="5000"
        step="any"
        required
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  )
}
