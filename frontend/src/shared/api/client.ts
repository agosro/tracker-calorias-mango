import { accessToken } from './auth.ts'

const OFFLINE = 'No me pude conectar. Fijate si la app está andando y probá de nuevo.'

/** Error con un mensaje para mostrar tal cual. */
export class ApiError extends Error {
  status: number

  constructor(message: string, status = 0) {
    super(message)
    this.status = status
  }
}

export async function request<T>(method: string, path: string, body?: object): Promise<T> {
  // Un audio viaja tal cual; lo demás, como JSON
  const isFile = body instanceof Blob
  let response: Response
  try {
    const token = await accessToken()
    response = await fetch(`/api${path}`, {
      method,
      headers: {
        'Content-Type': isFile ? body.type : 'application/json',
        ...(token && { Authorization: `Bearer ${token}` }),
      },
      body: isFile ? body : body && JSON.stringify(body),
    })
  } catch {
    throw new ApiError(OFFLINE)
  }
  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError((data as { message?: string } | null)?.message ?? OFFLINE, response.status)
  }
  return data as T
}
