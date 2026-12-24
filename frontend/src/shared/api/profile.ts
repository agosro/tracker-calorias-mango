import type { Nutrition } from './chat.ts'
import { request } from './client.ts'

export type Theme = 'cream' | 'green' | 'dark'

export interface Preferences {
  theme: Theme
}

export function getPreferences() {
  return request<Preferences>('GET', '/profile/preferences')
}

export function savePreferences(preferences: Preferences) {
  return request<Preferences>('PUT', '/profile/preferences', preferences)
}

export function getGoals() {
  return request<Nutrition>('GET', '/profile/goals')
}

export function saveGoals(goals: Nutrition) {
  return request<Nutrition>('PUT', '/profile/goals', goals)
}
