import { toLocalIso } from '../utils/dates.ts'
import type { LabelFood } from './foods.ts'
import { request } from './client.ts'

export type MealKind = 'breakfast' | 'lunch' | 'merienda' | 'dinner' | 'snack'
export type FoodState = 'raw' | 'cooked' | 'not_applicable'

export interface Nutrition {
  kcal: number
  protein: number
  carbs: number
  fat: number
}

export interface Entry extends Nutrition {
  id: string
  name: string
  grams: number
  amount_text: string | null
  state: FoodState
  estimated: boolean
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  question: 'amount' | 'meal' | 'save' | null
  missing_amounts: number
  greeting: boolean
  saved: boolean
  offer_manual: boolean
  can_retry: boolean
  suggested_meal: MealKind | null
  entries: Entry[]
  total: Nutrition | null
}

/** Solo los de hoy: el chat arranca limpio cada día. */
export function listMessages() {
  const since = toLocalIso(new Date(new Date().setHours(0, 0, 0, 0)))
  return request<ChatMessage[]>('GET', `/chat/messages?since=${encodeURIComponent(since)}`)
}

/** Devuelve el mensaje guardado y la respuesta. */
export function sendMessage(text: string, day: string | null) {
  const body = { text, sent_at: toLocalIso(new Date()), day }
  return request<ChatMessage[]>('POST', '/chat/messages', body)
}

/** Cambia un registro por los datos que cargó ella. */
export function saveEntryLabel(messageId: string, entryId: string, food: LabelFood) {
  const path = `/chat/messages/${messageId}/entries/${entryId}/label`
  return request<ChatMessage>('PUT', path, food)
}

export function changeState(messageId: string, entryId: string, state: 'raw' | 'cooked') {
  return request<ChatMessage>('PATCH', `/chat/messages/${messageId}/entries/${entryId}`, { state })
}

/** Para corregir un registro fuera del chat. */
export function changeEntryState(entryId: string, state: 'raw' | 'cooked') {
  return request<null>('PATCH', `/chat/entries/${entryId}`, { state })
}

/** El texto de una grabación. No anota nada: se confirma antes de enviarlo. */
export function transcribe(audio: Blob) {
  return request<{ text: string }>('POST', '/chat/transcriptions', audio)
}
