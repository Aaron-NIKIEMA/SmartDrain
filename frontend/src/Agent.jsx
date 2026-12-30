import { useEffect, useMemo, useState } from 'react'
import { MapContainer, Marker, Polyline, useMap } from 'react-leaflet'
import { api, heure, km, nombre, useDonnees } from './api.js'
import { Badge, ETATS, Icone } from './composants.jsx'
import { Fond } from './Carte.jsx'
import { depotIcone, repere } from './Tournee.jsx'
import Connexion from './Connexion.jsx'
import { ajouter, annuler, ecrire, envoyer, lire, purger, useActions } from './file.js'

const MEMOIRE = 'smartdrain-tournee'

function Cadrer({ de, vers }) {
  const carte = useMap()
  useEffect(() => { carte.fitBounds([de, vers], { padding: [36, 36], maxZoom: 17 }) }, [String(de), String(vers), carte])
  return null
}

export default function Agent() {
  const { donnees, erreur, charger } = useDonnees('/tournee')
  const [memoire] = useState(() => lire(MEMOIRE, null))
  const actions = useActions()
  const [connecte, setConnecte] = useState(null) // null : inconnu (hors ligne)
  const [dialogue, setDialogue] = useState(false)
  const [message, setMessage] = useState('')
  const t = donnees ?? memoire

  useEffect(() => { if (donnees) ecrire(MEMOIRE, donnees) }, [donnees])
  useEffect(() => {
    document.title = 'SmartDrain Agent'
    if (import.meta.env.PROD) navigator.serviceWorker?.register('/sw.js', { scope: '/agent' }).catch(() => {})
    navigator.storage?.persist?.() // demande au téléphone de ne pas effacer la file
  }, [])
  useEffect(() => {
    if (connecte !== null || erreur || !donnees) return
    api('/connexion').then((r) => { setConnecte(r.connecte); setDialogue(!r.connecte) }).catch(() => {})
  }, [connecte, erreur, donnees])
  useEffect(() => {
    let actif = true
    async function tenter() {
      const bilan = await envoyer()
      if (!actif) return
      if (bilan.connexion) setConnecte((c) => { if (c !== false) setDialogue(true); return false })
      if (bilan.refus) setMessage(`Action refusée. ${bilan.refus}`)
      if (bilan.envoyees) { await charger(); purger() }
    }
    tenter()
    const id = setInterval(tenter, 2000)
    window.addEventListener('online', tenter)
    return () => { actif = false; clearInterval(id); window.removeEventListener('online', tenter) }
  }, [charger])

  // Une action faite sur ce téléphone compte tout de suite, même avant l'envoi.
  const arrets = useMemo(() => {
    const locales = new Set(actions.map((a) => a.point_id))
    return (t?.demarree_le ? t.arrets : []).filter((a) => a.point)
      .map((a) => (locales.has(a.point_id) ? { ...a, statut: 'fait' } : a))
  }, [t, actions])
  const restants = arrets.filter((a) => a.statut !== 'fait')
  const [suivant, ...apres] = restants
  const attente = actions.filter((a) => a.etat !== 'envoyee')
  const derniere = attente.at(-1)
  const precedent = suivant && t.arrets.filter((a) => a.ordre < suivant.ordre && a.point).at(-1)?.point
  const depart = precedent ?? t?.depot

  function vider() {
    setMessage(ajouter(suivant.point) ? '' : "Ce téléphone ne peut pas garder l'action : ne fermez pas l'application avant l'envoi.")
    navigator.vibrate?.(60)
    window.scrollTo(0, 0)
  }

  return (
    <div className="agent">
      <header className="agent-tete">
        <Icone nom="water_damage" /><h1>SmartDrain</h1>
        {arrets.length > 0 && <span className="mono"><Icone nom="route" />
          {Math.min(arrets.length - restants.length + 1, arrets.length)} / {arrets.length}</span>}
      </header>
      {erreur && <p className="agent-bandeau" role="status"><Icone nom="cloud_off" />
        <span>Hors ligne{attente.length > 0 && ` – ${attente.length} action${attente.length > 1 ? 's' : ''} en attente d'envoi`}
          {t && <small>Données de {heure(t.maintenant)}</small>}</span></p>}
      {connecte === false && <p className="agent-bandeau"><span>Connectez-vous pour envoyer vos actions.</span>
        <button className="bouton" onClick={() => setDialogue(true)}>Se connecter</button></p>}
      <main>
        {message && <p className="note forte" role="alert">{message}</p>}
        {derniere && <div className="agent-fait" role="status">
          <Icone nom="check_circle" /><div><strong>Panier vidé</strong><small>{derniere.nom}</small></div>
          <button className="bouton" disabled={derniere.etat !== 'attente'} onClick={() => annuler(derniere.action_id)}>Annuler</button>
        </div>}
        {suivant ? <>
          <section className="agent-suivant" aria-label="Prochain panier">
            <div className="ligne"><Badge etat={suivant.point.etat} />
              <span className="agent-distance"><Icone nom="near_me" />{km(suivant.troncon_m)}
                <small>depuis {precedent ? "l'arrêt précédent" : 'le dépôt'}</small></span></div>
            <h2>{suivant.point.nom}</h2>
            {suivant.point.emplacement && <p className="discret">{suivant.point.emplacement}</p>}
            {suivant.statut === 'a_refaire' && <p className="note forte">Déjà déclaré vidé, mais le capteur mesure toujours un panier plein. Vérifiez le panier et le capteur.</p>}
            <div className="agent-niveau">
              <div className="ligne"><span>{suivant.point.muet ? 'Dernier remplissage connu' : 'Remplissage'}</span>
                <strong className={`texte-${suivant.point.etat}`}>{nombre(suivant.point.remplissage, '%')}</strong></div>
              <div className="jauge"><i className={suivant.point.etat} style={{ width: `${suivant.point.remplissage ?? 0}%` }} /></div>
            </div>
            <div className="agent-carte" aria-hidden="true">
              <MapContainer center={[suivant.point.lat, suivant.point.lon]} zoom={16} zoomControl={false} dragging={false}
                touchZoom={false} scrollWheelZoom={false} doubleClickZoom={false} keyboard={false}>
                <Fond />
                <Polyline positions={t.trace} pathOptions={{ color: '#004442', weight: 5 }} interactive={false} />
                {!precedent && <Marker position={[t.depot.lat, t.depot.lon]} icon={depotIcone} interactive={false} />}
                <Marker position={[suivant.point.lat, suivant.point.lon]} interactive={false}
                  icon={repere(suivant.ordre, suivant.point.etat, false, false)} />
                <Cadrer de={[depart.lat, depart.lon]} vers={[suivant.point.lat, suivant.point.lon]} />
              </MapContainer>
            </div>
            <a className="bouton grand" target="_blank" rel="noreferrer"
              href={`https://www.google.com/maps/dir/?api=1&destination=${suivant.point.lat},${suivant.point.lon}`}>
              <Icone nom="directions" />Itinéraire</a>
            <button className="bouton principal grand" onClick={vider}><Icone nom="check_circle" />Panier vidé</button>
          </section>
          {apres.length > 0 && <section aria-label="Arrêts suivants">
            <div className="ligne agent-titre"><h2>Arrêts suivants</h2><span className="mono">{apres.length} restant{apres.length > 1 ? 's' : ''}</span></div>
            <ol>{apres.map((a) => <li key={a.point_id}>
              <span className={`numero ${a.point.etat}`}>{a.ordre}</span>
              <div><strong>{a.point.nom}</strong><span className="mono">{nombre(a.point.remplissage, '%')} · +{km(a.troncon_m)}</span></div>
              <span className={`texte-${a.point.etat} etat`} role="img" aria-label={ETATS[a.point.etat].libelle}><Icone nom={ETATS[a.point.etat].icone} /></span>
            </li>)}</ol>
          </section>}
        </> : <section className="agent-vide">
          <Icone nom={arrets.length ? 'check_circle' : 'route'} />
          <h2>{arrets.length ? 'Tous les paniers sont faits' : !t ? (erreur ? 'Aucune tournée enregistrée' : 'Chargement…') : 'Pas de tournée en cours'}</h2>
          <p>{arrets.length ? 'Retournez au dépôt.' : !t && erreur ? 'Reconnectez-vous au réseau pour la recevoir.'
            : 'Elle apparaîtra ici dès que le gestionnaire la démarre.'}</p>
        </section>}
      </main>
      {dialogue && <Connexion titre="Connexion de l'agent" fermer={() => setDialogue(false)}
        fini={() => { setConnecte(true); setDialogue(false) }} />}
    </div>
  )
}
