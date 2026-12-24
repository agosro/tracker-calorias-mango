function format(value: number, decimals: number): string {
  return value.toLocaleString('es-AR', { maximumFractionDigits: decimals })
}

export const formatKcal = (kcal: number) => `${format(kcal, 0)} kcal`
export const formatGrams = (grams: number) => `${format(grams, 0)} g`
export const formatMacro = (grams: number) => `${format(grams, 1)} g`
