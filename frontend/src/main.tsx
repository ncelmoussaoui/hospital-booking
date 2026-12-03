import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from './App.tsx'
import './index.css'

// Zentraler Speicher für geladene API-Daten (TanStack Query).
// staleTime: Daten gelten 30 Sekunden als aktuell -> kein erneutes Laden bei jedem Klick.
// retry: bei einem Fehler noch 1× versuchen (hilft, wenn der Live-Server gerade aufwacht).
const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 30_000, retry: 1 },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
)
