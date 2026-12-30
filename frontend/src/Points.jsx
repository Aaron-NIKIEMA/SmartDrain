import { useEffect, useRef, useState } from 'react'
import { MapContainer, Marker, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import { api, nombre } from './api.js'
import { Badge, Coupure, Dialogue, Entete, Icone, svg } from './composants.jsx'
import { CENTRE, Fond } from './Carte.jsx'

const VIERGE = { nom: '', emplacement: '', lat: null, lon: null, seuil_dechets: 80, seuil_eau: 40, minutes: 10 }
const epingle = L.divIcon({ className: '', iconSize: [30, 30], iconAnchor: [15, 15], html: `<span class="epingle">${svg('location_on')}</span>` })

function Choix({ lat, lon, placer }) {
  const carte = useMap()
  useMapEvents({ click: (e) => { const p = e.latlng.wrap(); placer(p.lat, p.lng) } })
  useEffect(() => { if (lat != null) carte.panTo([lat, lon]) }, [lat, lon, carte])
  return lat == null ? null : <Marker position={[lat, lon]} icon={epingle} />
}

export default function Points({ points, agir, rafraichir }) {
  const [f, setF] = useState(VIERGE)
  const [edite, setEdite] = useState(null)
  const [erreur, setErreur] = useState('')
  const [occupe, setOccupe] = useState(false)
  const [cle, setCle] = useState(null)
  const [retrait, setRetrait] = useState(null)
  const formulaire = useRef()
  const liste = points.donnees?.points ?? []
  const champ = (nom) => ({ value: f[nom], onChange: (e) => setF({ ...f, [nom]: e.target.value }) })
  const annuler = () => { setF(VIERGE); setEdite(null); setErreur('') }

  function modifier(p) {
    setEdite(p)
    setErreur('')
    setF({ ...p, minutes: p.intervalle_s / 60 })
    formulaire.current.scrollIntoView({ block: 'nearest' })
  }
  async function valider(e) {
    e.preventDefault()
    if (f.lat == null) return setErreur('Cliquez sur la carte pour placer le panier.')
    setErreur('')
    setOccupe(true)
    const corps = {
      nom: f.nom, emplacement: f.emplacement, lat: f.lat, lon: f.lon,
      seuil_dechets: Number(f.seuil_dechets), seuil_eau: Number(f.seuil_eau),
      intervalle_s: Math.round(Number(f.minutes) * 60),
    }
    const cible = edite
    // Le formulaire reste utilisable si la connexion est annulée.
    const promesse = agir(() => api(cible ? `/points/${cible.id}` : '/points', { methode: cible ? 'PUT' : 'POST', corps }))
    setOccupe(false)
    const r = await promesse
    if (!r) return
    annuler()
    if (!cible) setCle({ nom: r.point.nom, cle: r.cle })
  }
  async function renouveler() {
    const r = await agir(() => api(`/points/${edite.id}/cle`, { methode: 'POST' }))
    if (r) setCle({ nom: edite.nom, cle: r.cle })
  }
  async function retirer() {
    const p = retrait
    setRetrait(null)
    await agir(() => api(`/points/${p.id}`, { methode: 'DELETE' }))
    if (edite?.id === p.id) annuler()
  }

  return (
    <>
      <Entete titre="Points de collecte" charger={rafraichir}
        detail={points.donnees ? `${liste.length} paniers enregistrés` : 'Chargement…'} />
      <Coupure erreur={points.erreur} />
      <div className="contenu deux">
        <div className="tableau">
          <table>
            <thead><tr><th>Nom</th><th>Emplacement</th><th>Seuils</th><th>État</th><th><span className="cache">Actions</span></th></tr></thead>
            <tbody>
              {liste.map((p) => (
                <tr key={p.id} className={edite?.id === p.id ? 'choisie' : ''}>
                  <td><strong>{p.nom}</strong><span className="mono discret">#{p.code}</span></td>
                  <td>{p.emplacement || '—'}</td>
                  <td className="mono">{nombre(p.seuil_dechets, '%')} · {nombre(p.seuil_eau, 'cm')}</td>
                  <td><Badge etat={p.etat} /></td>
                  <td className="gestes">
                    <button className="lien" aria-label={`Modifier ${p.nom}`} onClick={() => modifier(p)}>Modifier</button>
                    <button className="lien" aria-label={`Retirer ${p.nom}`} onClick={() => setRetrait(p)}>Retirer</button>
                  </td>
                </tr>
              ))}
              {points.donnees && !liste.length && <tr><td colSpan="5" className="vide">Aucun panier enregistré.</td></tr>}
            </tbody>
          </table>
        </div>
        <form className="carton" ref={formulaire} onSubmit={valider}>
          <h2>{edite ? `Modifier #${edite.code}` : 'Ajouter un panier'}</h2>
          <label>Nom du panier
            <input required maxLength="80" placeholder="Ex. : Av. de la Liberté — Centre" {...champ('nom')} /></label>
          <label>Emplacement (facultatif)
            <input maxLength="120" placeholder="Ex. : Secteur 4, regard nord" {...champ('emplacement')} /></label>
          <div className="position">
            <div className="ligne"><b>Position sur la carte</b>
              <span className="mono">{f.lat == null ? 'non placée' : `${f.lat.toFixed(4)}, ${f.lon.toFixed(4)}`}</span></div>
            <MapContainer center={CENTRE} zoom={14}><Fond />
              <Choix lat={f.lat} lon={f.lon} placer={(lat, lon) => setF((x) => ({ ...x, lat, lon }))} /></MapContainer>
            <small>Cliquez sur la carte pour placer le panier.</small>
          </div>
          <div className="paire">
            <label>Seuil déchets (%)<input type="number" required min="20" max="95" step="any" {...champ('seuil_dechets')} /></label>
            <label>Seuil eau (cm)<input type="number" required min="5" max="300" step="any" {...champ('seuil_eau')} /></label>
          </div>
          <label>Une mesure toutes les (minutes)
            <input type="number" required min="0.08" max="1440" step="any" {...champ('minutes')} /></label>
          <small>Sans mesure valide pendant 3 fois ce délai, le capteur est signalé muet.</small>
          {erreur && <p className="erreur" role="alert">{erreur}</p>}
          <button className="bouton principal large" disabled={occupe}>
            <Icone nom={edite ? 'check_circle' : 'add_location_alt'} />{edite ? 'Enregistrer' : 'Ajouter le panier'}</button>
          {edite && <div className="actions">
            <button type="button" className="bouton" onClick={annuler}>Annuler</button>
            <button type="button" className="bouton" onClick={renouveler}>Nouvelle clé de capteur</button></div>}
        </form>
      </div>
      {cle && <Dialogue titre="Clé du capteur" fermer={() => setCle(null)}>
        <p>Copiez cette clé dans le programme de l'ESP32 de « {cle.nom} ». Elle ne sera plus affichée, et remplace toute clé précédente.</p>
        <code className="cle">{cle.cle}</code>
        <div className="actions"><button className="bouton principal" onClick={() => setCle(null)}>J'ai copié la clé</button></div>
      </Dialogue>}
      {retrait && <Dialogue titre="Retirer ce panier ?" fermer={() => setRetrait(null)}>
        <p>« {retrait.nom} » ne sera plus suivi et son capteur sera refusé. Ses mesures passées sont conservées.</p>
        <div className="actions"><button className="bouton" onClick={() => setRetrait(null)}>Annuler</button>
          <button className="bouton principal" onClick={retirer}>Retirer le panier</button></div>
      </Dialogue>}
    </>
  )
}
