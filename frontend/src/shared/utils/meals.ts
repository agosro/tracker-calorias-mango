import type { MealKind } from '../api/chat.ts'

/** Las comidas del día, en orden, con su nombre. */
export const MEALS: [MealKind, string][] = [
  ['breakfast', 'Desayuno'],
  ['lunch', 'Almuerzo'],
  ['merienda', 'Merienda'],
  ['dinner', 'Cena'],
  ['snack', 'Snack'],
]
