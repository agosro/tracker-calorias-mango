import { useEffect, useRef, useState } from 'react'
import { transcribe } from '../../shared/api/chat.ts'
import { ApiError } from '../../shared/api/client.ts'

const MAX_MS = 60_000
const NO_MICROPHONE = 'No pude usar el micrófono. Revisá que la app tenga permiso.'

export type RecorderStatus = 'idle' | 'recording' | 'writing'

/** Graba, pide el texto y lo entrega. El audio no se guarda. */
export function useRecorder(onText: (text: string) => void) {
  const [status, setStatus] = useState<RecorderStatus>('idle')
  const [error, setError] = useState<string | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)

  const stop = () => {
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }

  // Si se cierra la pantalla, se apaga el micrófono
  useEffect(() => stop, [])

  async function write(audio: Blob) {
    setStatus('writing')
    try {
      onText((await transcribe(audio)).text)
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
    } finally {
      setStatus('idle')
    }
  }

  async function start() {
    setError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const next = new MediaRecorder(stream)
      const chunks: Blob[] = []
      const limit = setTimeout(stop, MAX_MS)
      next.ondataavailable = (event) => chunks.push(event.data)
      next.onstop = () => {
        clearTimeout(limit)
        stream.getTracks().forEach((track) => track.stop())
        void write(new Blob(chunks, { type: next.mimeType }))
      }
      next.start()
      recorder.current = next
      setStatus('recording')
    } catch {
      setError(NO_MICROPHONE)
    }
  }

  return { status, error, toggle: () => (status === 'recording' ? stop() : void start()) }
}
