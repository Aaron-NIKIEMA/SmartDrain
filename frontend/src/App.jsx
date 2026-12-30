import { useEffect, useRef, useState } from 'react'
import { Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { api, useDonnees } from './api.js'
import { Dialogue, Icone } from './composants.jsx'
import Carte from './Carte.jsx'
import Tournee from './Tournee.jsx'
import Alertes from './Alertes.jsx'
import Points from './Points.jsx'

function Connexion({ fini, fermer }) {
  const [mdp, setMdp] = useState('')
  const [erreur, setErreur] = useState('')
  async function valider(e) {
    e.preventDefault()
    try {
      await api('/connexion', { methode: 'POST', corps: { mot_de_passe: mdp } })
      fini()
    } catch (e) { setErreur(e.message) }
  }
  return (
    <Dialogue titre="Connexion du gestionnaire" fermer={fermer}>
      <form onSubmit={valider}>
        <label>Mot de passe
          <input type="password" autoComplete="current-password" autoFocus required value={mdp} onChange={(e) => setMdp(e.target.value)} />
        </label>
        {erreur && <p className="erreur" role="alert">{erreur}</p>}
        <div className="actions">
          <button type="button" className="bouton" onClick={fermer}>Annuler</button>
          <button className="bouton principal">Se connecter</button>
        </div>
      </form>
    </Dialogue>
  )
}

export default function App() {
  const points = useDonnees('/points')
  const ouvertes = useDonnees('/alertes?statut=ouvertes')
  const [connecte, setConnecte] = useState(false)
  const [demande, setDemande] = useState(false)
  const [message, setMessage] = useState('')
  const enAttente = useRef(null)

  useEffect(() => { api('/connexion').then((r) => setConnecte(r.connecte)).catch(() => {}) }, [])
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
      setConnecte(false)
      setDemande(true)
      return new Promise((resolve) => { enAttente.current = () => resolve(agir(action)) })
    }
  }
  function fermerConnexion(ok) {
    setDemande(false)
    const suite = enAttente.current
    enAttente.current = null
    if (ok) { setConnecte(true); suite?.() }
  }
  const declarer = (p) => {
    const corps = { action_id: `${Date.now()}-${Math.random().toString(36).slice(2)}` }
    return agir(() => api(`/points/${p.id}/vidange`, { methode: 'POST', corps }))
  }
  async function basculer() {
    if (!connecte) return setDemande(true)
    try { await api('/connexion', { methode: 'DELETE' }); setConnecte(false) } catch (e) { setMessage(e.message) }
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
          <span><strong>{connecte ? 'Gestionnaire' : 'Consultation'}</strong>
            <small>{connecte ? 'Se déconnecter' : 'Se connecter'}</small></span>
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
      {demande && <Connexion fini={() => fermerConnexion(true)} fermer={() => fermerConnexion(false)} />}
      {message && <p className="message" role="alert">{message}</p>}
    </div>
  )
}
