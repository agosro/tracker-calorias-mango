import { request } from './client.ts'
import type { FoodMatch } from './diary.ts'
import { toLocalDay } from '../utils/dates.ts'

/** Los datos de un envase: valores para una cantidad de gramos. */
export interface LabelFood {
  name: string
  per_grams: number
  kcal: number
  protein: number
  carbs: number
  fat: number
  grams_per_unit: number | null
}

export interface MyFood {
  id: string
  name: string
  source: string
  state: 'raw' | 'cooked' | 'not_applicable'
  kcal: number
  protein: number
  carbs: number
  fat: number
  grams_per_unit: number | null
  favorite: boolean
  label: Omit<LabelFood, 'name' | 'grams_per_unit'>
}

export function getFoods() {
  return request<MyFood[]>('GET', '/foods')
}

/** Guarda un alimento propio. */
export function addLabelFood(food: LabelFood) {
  return request<FoodMatch>('POST', '/foods', food)
}

export function searchBrands(text: string) {
  return request<LabelFood[]>('GET', `/foods/brands?q=${encodeURIComponent(text)}`)
}

export function editFood(id: string, food: LabelFood) {
  // Lo anotado hoy con ese alimento se recalcula; los días anteriores no
  return request<MyFood>('PUT', `/diary/days/${toLocalDay(new Date())}/foods/${id}`, food)
}

export function setFavorite(id: string, favorite: boolean) {
  return request<MyFood>('PUT', `/foods/${id}/favorite`, { favorite })
}

export function removeFood(id: string) {
  return request<null>('DELETE', `/foods/${id}`)
}
