import { useEffect, useState } from 'react'
import LandingPage from './features/landing/LandingPage'
import ShipmentsPage from './features/shipments/ShipmentsPage'

function App() {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const update = () => setHash(window.location.hash)
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return hash === '#shipments' || hash.startsWith('#shipments/') ? <ShipmentsPage hash={hash} /> : <LandingPage />
}
export default App
