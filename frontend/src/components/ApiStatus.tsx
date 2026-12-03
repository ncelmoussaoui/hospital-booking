// Kleine Anzeige oben rechts: Ist das Backend erreichbar?
import { useHealth } from '../hooks/queries'

export function ApiStatus() {
  const { isPending, isError } = useHealth()

  if (isPending) return <span className="status status-pending">API: prüfe …</span>
  if (isError) return <span className="status status-error">API: nicht erreichbar</span>
  return <span className="status status-ok">API: online</span>
}
