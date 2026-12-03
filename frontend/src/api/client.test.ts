import { describe, expect, it, vi } from 'vitest'

import { API_URL, ApiError, apiFetch } from './client'

function stubFetch(response: Response | Error) {
  const fetchMock = vi.fn(async () => {
    if (response instanceof Error) throw response
    return response
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

describe('apiFetch', () => {
  it('ruft die richtige Adresse auf und liefert die Daten', async () => {
    const fetchMock = stubFetch(json([{ id: 1, name: 'Kardiologie' }]))

    const data = await apiFetch<{ id: number; name: string }[]>('/specialties')

    expect(fetchMock).toHaveBeenCalledWith(`${API_URL}/specialties`, undefined)
    expect(data).toEqual([{ id: 1, name: 'Kardiologie' }])
  })

  it('übernimmt die Fehlermeldung der API (z. B. 409)', async () => {
    stubFetch(json({ detail: 'Slot ist nicht mehr frei' }, 409))

    const error = await apiFetch('/appointments').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 409, message: 'Slot ist nicht mehr frei' })
  })

  it('fasst Prüf-Fehler (422) zu einem Text zusammen', async () => {
    stubFetch(json({ detail: [{ msg: 'Feld fehlt' }, { msg: 'Ungültige E-Mail' }] }, 422))

    await expect(apiFetch('/patients')).rejects.toMatchObject({
      status: 422,
      message: 'Feld fehlt, Ungültige E-Mail',
    })
  })

  it('hat eine Ersatz-Meldung, wenn der Fehler kein JSON ist', async () => {
    stubFetch(new Response('Bad Gateway', { status: 502 }))

    await expect(apiFetch('/doctors')).rejects.toMatchObject({
      status: 502,
      message: 'Anfrage fehlgeschlagen (HTTP 502)',
    })
  })

  it('meldet status 0, wenn der Server nicht erreichbar ist', async () => {
    stubFetch(new TypeError('Failed to fetch'))

    await expect(apiFetch('/health')).rejects.toMatchObject({
      status: 0,
      message: 'Server nicht erreichbar',
    })
  })

  it('liefert undefined bei 204 (kein Inhalt)', async () => {
    stubFetch(new Response(null, { status: 204 }))

    await expect(apiFetch('/slots/1', { method: 'DELETE' })).resolves.toBeUndefined()
  })
})
