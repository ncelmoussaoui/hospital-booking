// Hooks zum Laden von Daten mit TanStack Query.
// Eine Komponente schreibt nur:  const { data, isPending, error } = useDoctors()
// TanStack Query kümmert sich um Laden, Fehler, erneutes Versuchen und
// Zwischenspeichern (dieselben Daten werden nicht doppelt geladen).
import { useQuery } from '@tanstack/react-query'

import { getDoctors, getHealth, getSpecialties } from '../api/endpoints'

export function useHealth() {
  return useQuery({ queryKey: ['health'], queryFn: getHealth, retry: false })
}

export function useSpecialties() {
  return useQuery({ queryKey: ['specialties'], queryFn: getSpecialties })
}

export function useDoctors() {
  return useQuery({ queryKey: ['doctors'], queryFn: getDoctors })
}
