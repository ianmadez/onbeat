import { createContext } from 'react'

/** False while another tab of the app covers this one: players go quiet. */
export const PageActive = createContext(true)
