import type { Entry, FoodState, MealKind, Nutrition } from './chat.ts'
import { request } from './client.ts'

export interface Day {
  day: string
  total: Nutrition
  goals: Nutrition
  remaining: Nutrition
  meals: { kind: MealKind; total: Nutrition; entries: Entry[] }[]
}

export interface FoodMatch {
  source: string
  source_id: string
  name: string
  state: FoodState
  kcal: number
  saved: boolean
  query: string
  /** Para contarlo en unidades; null si solo va en gramos. */
  unit: { name: string; grams: number } | null
}

export interface NewEntry {
  day: string
  meal: MealKind
  /** Va una de las dos. */
  grams?: number
  units?: number
  name: string
  state: FoodState
  source: string
  source_id: string
  query: string
}

export function getDay(day: string) {
  return request<Day>('GET', `/diary/days/${day}`)
}

export interface Month {
  days: { day: string; complete: boolean }[]
  complete_days: number
}

export function getMonth(year: number, month: number) {
  return request<Month>('GET', `/diary/months/${year}/${month}`)
}

export function searchFoods(text: string) {
  return request<FoodMatch[]>('GET', `/foods/search?q=${encodeURIComponent(text)}`)
}

export function addEntry(entry: NewEntry) {
  return request<Day>('POST', '/diary/entries', entry)
}

export function changeEntry(id: string, change: { grams?: number; meal?: MealKind }) {
  return request<Day>('PATCH', `/diary/entries/${id}`, change)
}

export function deleteEntry(id: string) {
  return request<Day>('DELETE', `/diary/entries/${id}`)
}
