// Datentypen, wie die API sie zurückgibt – gleiche Feldnamen wie die
// "…Read"-Schemas im Backend (app/models/). Ändert sich dort ein Feld,
// muss es hier auch geändert werden; TypeScript zeigt dann alle betroffenen Stellen.

export type Specialty = {
  id: number
  name: string
  description: string | null
}

export type Doctor = {
  id: number
  first_name: string
  last_name: string
  specialty_id: number
}

export type SlotStatus = 'available' | 'booked'

export type Slot = {
  id: number
  doctor_id: number
  start_time: string // ISO-Zeit in UTC, z. B. "2026-12-07T08:00:00Z"
  end_time: string
  status: SlotStatus
}

export type Health = {
  status: string
}
