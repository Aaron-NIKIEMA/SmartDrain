import { useEffect, useRef, useState } from 'react'
import { Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { api, useDonnees } from './api.js'
import { Icone } from './composants.jsx'
import Connexion from './Connexion.jsx'
import Carte from './Carte.jsx'
import Tournee from './Tournee.jsx'
import Alertes from './Alertes.jsx'
import Points from './Points.jsx'

export default function App() {
  const points = useDonnees('/points')
  const ouvertes = useDonnees('/alertes?statut=ouvertes')
  const [role, setRole] = useState(null) // gestionnaire | agent | null
  const [demande, setDemande] = useState(false)
  const [message, setMessage] = useState('')
  const enAttente = useRef(null)

  useEffect(() => { api('/connexion').then((r) => setRole(r.role)).catch(() => {}) }, [])
  useEffect(() => {
    if (!message) return
    const id = setTimeout(() => setMessage(''), 6000)
    return () => clearTimeout(id)
  }, [message])

  const rafraichir = () => { points.charger(); ouvertes.charger() }

  /** Exécute une action protégée ; demande le mot de passe si nécessaire, puis la reprend. */
  async function agir(action) {
    try {
      const r = await action()
      rafraichir()
      return r
    } catch (e) {
      if (e.statut !== 401) { setMessage(e.message); return undefined }
      setRole(null)
      setDemande(true)
      return new Promise((resolve) => { enAttente.current = () => resolve(agir(action)) })
    }
  }
  function fermerConnexion(r) {
    setDemande(false)
    const suite = enAttente.current
    enAttente.current = null
    if (r) { setRole(r.role); suite?.() }
  }
  const declarer = (p) => {
    const corps = { action_id: `${Date.now()}-${Math.random().toString(36).slice(2)}` }
    return agir(() => api(`/points/${p.id}/vidange`, { methode: 'POST', corps }))
  }
  async function basculer() {
    if (!role) return setDemande(true)
    try { await api('/connexion', { methode: 'DELETE' }); setRole(null) } catch (e) { setMessage(e.message) }
  }

  const nb = ouvertes.donnees?.nb_ouvertes ?? 0
  const props = { points, ouvertes, agir, declarer, rafraichir }
  return (
    <div className="app">
      <aside className="barre">
        <div className="marque">
          <span className="logo"><Icone nom="water_damage" /></span>
          <div><strong>SmartDrain</strong><small>Ouagadougou</small></div>
        </div>
        <nav aria-label="Navigation principale">
          <NavLink to="/carte"><Icone nom="map" />Carte</NavLink>
          <NavLink to="/tournee"><Icone nom="route" />Tournée</NavLink>
          <NavLink to="/alertes"><Icone nom="notifications_active" />Alertes
            {nb > 0 && <span className="compteur" aria-label={`${nb} ouvertes`}>{nb}</span>}</NavLink>
          <NavLink to="/points"><Icone nom="location_on" />Points</NavLink>
        </nav>
        <button className="profil" onClick={basculer}>
          <span className="avatar"><Icone nom="engineering" /></span>
          <span><strong>{{ gestionnaire: 'Gestionnaire', agent: 'Agent' }[role] ?? 'Consultation'}</strong>
            <small>{role ? 'Se déconnecter' : 'Se connecter'}</small></span>
        </button>
      </aside>
      <main>
        <Routes>
          <Route path="/carte" element={<Carte {...props} />} />
          <Route path="/tournee" element={<Tournee {...props} />} />
          <Route path="/alertes" element={<Alertes {...props} />} />
          <Route path="/points" element={<Points {...props} />} />
          <Route path="*" element={<Navigate to="/carte" replace />} />
        </Routes>
      </main>
      {demande && <Connexion titre="Connexion" fini={fermerConnexion} fermer={() => fermerConnexion(null)} />}
      {message && <p className="message" role="alert">{message}</p>}
    </div>
  )
}
