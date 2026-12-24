import { useEffect, useState } from 'react'
import type { LabelFood } from '../../shared/api/foods.ts'
import { ApiError } from '../../shared/api/client.ts'
import {
  changeState,
  listMessages,
  sendMessage,
  saveEntryLabel,
  type ChatMessage,
  type Entry,
} from '../../shared/api/chat.ts'

const UNEXPECTED = 'Algo falló. Probá de nuevo.'

export function useChat(day: string | null) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState<string | null>(null)
  const [changing, setChanging] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listMessages()
      .then(setMessages)
      .catch((cause: unknown) => setError(textOf(cause)))
      .finally(() => setLoading(false))
  }, [])

  /** Devuelve false si no se pudo enviar, para no perder lo escrito. */
  async function send(text: string): Promise<boolean> {
    setSending(text)
    setError(null)
    try {
      const added = await sendMessage(text, day)
      setMessages((current) => [...current, ...added])
      return true
    } catch (cause) {
      setError(textOf(cause))
      return false
    } finally {
      setSending(null)
    }
  }

  async function toggleState(message: ChatMessage, entry: Entry) {
    setChanging(entry.id)
    setError(null)
    try {
      const state = entry.state === 'raw' ? 'cooked' : 'raw'
      const updated = await changeState(message.id, entry.id, state)
      setMessages((current) => current.map((item) => (item.id === updated.id ? updated : item)))
    } catch (cause) {
      setError(textOf(cause))
    } finally {
      setChanging(null)
    }
  }

  /** El error lo muestra el formulario, que es quien lo está esperando. */
  async function correct(message: ChatMessage, entry: Entry, food: LabelFood) {
    const updated = await saveEntryLabel(message.id, entry.id, food)
    setMessages((current) => current.map((item) => (item.id === updated.id ? updated : item)))
  }

  return { messages, loading, sending, changing, error, send, toggleState, correct }
}

function textOf(cause: unknown): string {
  return cause instanceof ApiError ? cause.message : UNEXPECTED
}
