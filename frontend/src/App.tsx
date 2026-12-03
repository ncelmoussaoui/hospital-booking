import { ApiStatus } from './components/ApiStatus'
import { HomePage } from './pages/HomePage'

export default function App() {
  return (
    <div className="app">
      <header className="app-header">
        <h1>🏥 Terminbuchung</h1>
        <ApiStatus />
      </header>

      <main>
        <HomePage />
      </main>

      <footer className="app-footer">
        Demo-Projekt – alle Daten sind ausgedacht. Bitte keine echten Daten eingeben.
      </footer>
    </div>
  )
}
