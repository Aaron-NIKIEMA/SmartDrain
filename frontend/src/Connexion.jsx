import { useState } from 'react'
import { api } from './api.js'
import { Dialogue } from './composants.jsx'

export default function Connexion({ titre, fini, fermer }) {
  const [mdp, setMdp] = useState('')
  const [erreur, setErreur] = useState('')
  async function valider(e) {
    e.preventDefault()
    try {
      fini(await api('/connexion', { methode: 'POST', corps: { mot_de_passe: mdp } }))
    } catch (e) { setErreur(e.message) }
  }
  return (
    <Dialogue titre={titre} fermer={fermer}>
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
