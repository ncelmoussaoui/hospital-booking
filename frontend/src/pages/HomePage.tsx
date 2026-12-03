// Startseite (Schritt 14): Fachgebiete mit ihren Ärzten – echte Daten aus der API.
// Layout, Filter und Suche folgen in Schritt 15.
import { useDoctors, useSpecialties } from '../hooks/queries'

export function HomePage() {
  const specialties = useSpecialties()
  const doctors = useDoctors()

  if (specialties.isPending || doctors.isPending) {
    return (
      <p className="info">
        Lade Daten … (Der kostenlose Live-Server kann beim ersten Aufruf bis zu einer Minute
        brauchen.)
      </p>
    )
  }

  if (specialties.isError || doctors.isError) {
    const message = (specialties.error ?? doctors.error)?.message
    return (
      <div className="error" role="alert">
        <p>Daten konnten nicht geladen werden: {message}</p>
        <button
          type="button"
          onClick={() => {
            void specialties.refetch()
            void doctors.refetch()
          }}
        >
          Erneut versuchen
        </button>
      </div>
    )
  }

  if (specialties.data.length === 0) {
    return <p className="info">Noch keine Fachgebiete vorhanden.</p>
  }

  return (
    <section>
      <h2>Fachgebiete und Ärzte</h2>
      <ul className="specialty-list">
        {specialties.data.map((specialty) => {
          const doctorsHere = doctors.data.filter((d) => d.specialty_id === specialty.id)
          return (
            <li key={specialty.id} className="card">
              <h3>{specialty.name}</h3>
              {specialty.description && <p className="muted">{specialty.description}</p>}
              {doctorsHere.length === 0 ? (
                <p className="muted">Noch keine Ärzte.</p>
              ) : (
                <ul>
                  {doctorsHere.map((doctor) => (
                    <li key={doctor.id}>
                      Dr. {doctor.first_name} {doctor.last_name}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
