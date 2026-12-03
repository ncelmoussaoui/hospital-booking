// Wird vor jedem Test geladen.
// jest-dom: zusätzliche Prüfungen wie expect(element).toBeInTheDocument()
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

afterEach(() => {
  cleanup() // gerenderte Komponenten wieder entfernen
  vi.unstubAllGlobals() // ausgetauschtes fetch() zurücksetzen
})
