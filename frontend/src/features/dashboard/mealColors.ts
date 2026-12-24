import type { MealKind } from '../../shared/api/chat.ts'

export const MEAL_STROKES: Record<MealKind, string> = {
  breakfast: 'stroke-breakfast',
  lunch: 'stroke-lunch',
  merienda: 'stroke-merienda',
  dinner: 'stroke-dinner',
  snack: 'stroke-snack',
}

export const MEAL_DOTS: Record<MealKind, string> = {
  breakfast: 'bg-breakfast',
  lunch: 'bg-lunch',
  merienda: 'bg-merienda',
  dinner: 'bg-dinner',
  snack: 'bg-snack',
}
