import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithQuery, stubApi } from '../test/utils'
import { HomePage } from './HomePage'

const specialties = [
  { id: 1, name: 'Kardiologie', description: 'Herz und Kreislauf' },
  { id: 2, name: 'Dermatologie', description: null },
]
const doctors = [
  { id: 10, first_name: 'Jonas', last_name: 'Wolf', specialty_id: 1 },
  { id: 11, first_name: 'Lea', last_name: 'Schäfer', specialty_id: 1 },
]

describe('HomePage', () => {
  it('zeigt Fachgebiete mit den passenden Ärzten', async () => {
    stubApi({ '/specialties': { body: specialties }, '/doctors': { body: doctors } })

    renderWithQuery(<HomePage />)

    expect(screen.getByText(/Lade Daten/)).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Kardiologie' })).toBeInTheDocument()
    expect(screen.getByText('Herz und Kreislauf')).toBeInTheDocument()
    expect(screen.getByText('Dr. Jonas Wolf')).toBeInTheDocument()
    expect(screen.getByText('Dr. Lea Schäfer')).toBeInTheDocument()
    // Dermatologie hat (noch) keine Ärzte
    expect(screen.getByText('Noch keine Ärzte.')).toBeInTheDocument()
  })

  it('zeigt eine Fehlermeldung und lädt nach Klick erneut', async () => {
    stubApi({
      '/specialties': { status: 500, body: { detail: 'Interner Serverfehler' } },
      '/doctors': { body: doctors },
    })

    renderWithQuery(<HomePage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('Interner Serverfehler')

    // Jetzt funktioniert der Server wieder -> "Erneut versuchen" lädt die Daten
    stubApi({ '/specialties': { body: specialties }, '/doctors': { body: doctors } })
    await userEvent.click(screen.getByRole('button', { name: 'Erneut versuchen' }))

    expect(await screen.findByText('Dr. Jonas Wolf')).toBeInTheDocument()
  })

  it('zeigt einen Hinweis, wenn es noch keine Fachgebiete gibt', async () => {
    stubApi({ '/specialties': { body: [] }, '/doctors': { body: [] } })

    renderWithQuery(<HomePage />)

    expect(await screen.findByText('Noch keine Fachgebiete vorhanden.')).toBeInTheDocument()
  })
})
