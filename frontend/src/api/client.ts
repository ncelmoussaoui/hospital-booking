// Zentrale Stelle für alle Anfragen an das Backend.
// Jede Komponente ruft die API NUR über apiFetch() auf – so sind Adresse,
// Fehlerbehandlung (und ab Schritt 17 der Login-Token) an EINEM Ort.

// Adresse der API: lokal aus .env.development, beim Build aus VITE_API_URL
export const API_URL = (import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '')

// Fehler mit HTTP-Status, damit die Oberfläche z. B. 404 und 409 unterscheiden kann.
// status 0 = Server gar nicht erreichbar (offline, falsche Adresse, CORS)
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

// FastAPI schickt Fehler als {"detail": "Text"} oder bei 422 als
// {"detail": [{"msg": "…"}, …]} – beides wird zu einem lesbaren Text.
function errorMessage(body: unknown, status: number): string {
  if (body !== null && typeof body === 'object' && 'detail' in body) {
    const detail = body.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => (item && typeof item.msg === 'string' ? item.msg : null))
        .filter((msg): msg is string => msg !== null)
      if (messages.length > 0) return messages.join(', ')
    }
  }
  return `Anfrage fehlgeschlagen (HTTP ${status})`
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, init)
  } catch {
    throw new ApiError(0, 'Server nicht erreichbar')
  }

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null)
    throw new ApiError(response.status, errorMessage(body, response.status))
  }

  // 204 = erfolgreich, aber ohne Inhalt (z. B. nach dem Löschen)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}
