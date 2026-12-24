import { toLocalDay } from '../utils/dates.ts'
import { request } from './client.ts'

/** Prepara los datos de ejemplo del invitado, para su día de hoy. */
export function startDemo() {
  return request<null>('POST', '/demo/start', { day: toLocalDay(new Date()) })
}
