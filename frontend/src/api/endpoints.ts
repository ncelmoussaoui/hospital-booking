// Eine Funktion pro API-Endpunkt. Die Komponenten kennen keine URLs,
// sondern rufen nur diese Funktionen auf.
import { apiFetch } from './client'
import type { Doctor, Health, Specialty } from './types'

export const getHealth = () => apiFetch<Health>('/health')

export const getSpecialties = () => apiFetch<Specialty[]>('/specialties')

export const getDoctors = () => apiFetch<Doctor[]>('/doctors')
