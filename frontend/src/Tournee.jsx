import { useEffect, useMemo, useState } from 'react'
import { MapContainer, Marker, Polyline, ScaleControl, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import { api, heure, nombre, useDonnees } from './api.js'
import { Badge, BoutonVidange, Coupure, Dialogue, Entete, ETATS, Icone, svg } from './composants.jsx'
import { CENTRE, Fond } from './Carte.jsx'

const km = (m) => m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} km`

// Seuls un numéro, un état et des icônes locales entrent dans ce HTML.
const repere = (ordre, etat, fait, choisi) => L.divIcon({
  className: '', iconSize: [52, 28], iconAnchor: [26, 14],
  html: `<span class="marqueur etape ${fait ? 'normal' : etat} ${choisi ? 'choisi' : ''}">${ordre}${svg(fait ? 'check_circle' : ETATS[etat].icone)}</span>`,
})
const depotIcone = L.divIcon({
  className: '', iconSize: [84, 28], iconAnchor: [42, 14],
  html: `<span class="marqueur depot">${svg('local_shipping')}Dépôt</span>`,
})

function Vue({ trace, choisi }) {
  const carte = useMap()
  const cle = JSON.stringify(trace)
  useEffect(() => {
    if (trace.length > 1) carte.fitBounds(trace, { padding: [40, 40], maxZoom: 16 })
  }, [cle, carte])
  useEffect(() => { if (choisi) carte.panTo([choisi.lat, choisi.lon]) }, [choisi?.id, carte])
  useEffect(() => {
    const o = new ResizeObserver(() => carte.invalidateSize())
    o.observe(carte.getContainer())
    return () => o.disconnect()
  }, [carte])
  return null
}
function Clic({ placer }) {
  useMapEvents({ click: (e) => { const p = e.latlng.wrap(); placer({ lat: p.lat, lon: p.lng }) } })
  return null
}

export default function Tournee({ agir, declarer, rafraichir }) {
  const { donnees: t, erreur, charger } = useDonnees('/tournee')
  const [id, setId] = useState(null)
  const [placement, setPlacement] = useState(false)
  const [fin, setFin] = useState(false)
  const [occupe, setOccupe] = useState(false)

  const arrets = t?.arrets ?? []
  const enCours = t?.demarree_le != null
  const restants = arrets.filter((a) => a.statut === 'a_faire' || a.statut === 'a_refaire')
  const suivant = enCours ? restants[0] : null
  const choisi = arrets.find((a) => a.point_id === id)?.point
  const gain = t ? t.reference_m - t.distance_m : 0
  const reperes = useMemo(() => arrets.filter((a) => a.point).map((a) => ({
    ...a, icone: repere(a.ordre, a.point.etat, a.statut === 'fait', a.point_id === id),
  })), [t, id])

  async function lancer(action) {
    setOccupe(true)
    // La connexion peut être annulée : le bouton redevient alors utilisable.
    const promesse = agir(action)
    setTimeout(() => setOccupe(false), 1500)
    await promesse
    charger()
  }
  const demarrer = () => lancer(() => api('/tournee', { methode: 'POST' }))
  const terminer = () => { setFin(false); lancer(() => api('/tournee', { methode: 'DELETE' })) }
  const placer = (position) => { setPlacement(false); lancer(() => api('/depot', { methode: 'PUT', corps: position })) }
  const vider = async (p) => { await declarer(p); charger() }

  const detail = !t ? 'Calcul du trajet…'
    : enCours ? `${arrets.length - restants.length} / ${arrets.length} faits · démarrée à ${heure(t.demarree_le)}`
      : `${arrets.length} arrêt${arrets.length > 1 ? 's' : ''} proposé${arrets.length > 1 ? 's' : ''} · ${heure(t.maintenant)}`

  return (
    <div className="page-carte">
      <Entete titre="Tournée de collecte" detail={detail} charger={() => { charger(); rafraichir() }}>
        {t && !enCours && <button className="bouton" aria-pressed={placement} onClick={() => setPlacement(!placement)}>
          <Icone nom="local_shipping" />{placement ? 'Annuler' : 'Placer le dépôt'}</button>}
      </Entete>
      <Coupure erreur={erreur} />
      {placement ? <p className="bandeau" role="status">Cliquez sur la carte à l'endroit d'où partent les équipes.</p>
        : t && !enCours && !t.depot.defini &&
          <p className="bandeau">Le dépôt est à une position provisoire. Utilisez « Placer le dépôt » pour la corriger.</p>}
      {enCours && t.hors_tournee > 0 && <p className="bandeau urgent" role="status"><Icone nom="error" />
        {t.hors_tournee === 1 ? '1 nouveau panier est à vider' : `${t.hors_tournee} nouveaux paniers sont à vider`} hors de cette tournée.
        Terminez-la pour en calculer une nouvelle.</p>}
      <div className="corps">
        <div className={`cadre-carte ${placement ? 'viser' : ''}`}>
          <MapContainer center={CENTRE} zoom={14}>
            <Fond />
            <ScaleControl imperial={false} position="bottomright" />
            {t?.trace.length > 1 && <>
              <Polyline positions={t.trace} pathOptions={{ color: '#fff', weight: 9, opacity: 0.9 }} interactive={false} />
              <Polyline positions={t.trace} pathOptions={{ color: '#004442', weight: 5 }} interactive={false} /></>}
            {t && <Marker position={[t.depot.lat, t.depot.lon]} icon={depotIcone} interactive={false} />}
            {reperes.map((a) => <Marker key={a.point_id} position={[a.point.lat, a.point.lon]} icon={a.icone}
              interactive={!placement} zIndexOffset={a.point_id === id ? 1000 : 100 - a.ordre}
              title={`${a.ordre}. ${a.point.nom}`} eventHandlers={{ click: () => setId(a.point_id) }} />)}
            {placement && <Clic placer={placer} />}
            <Vue trace={t?.trace ?? []} choisi={choisi} />
          </MapContainer>
        </div>
        <section className="panneau" aria-label="Arrêts de la tournée">
          {arrets.length > 0 && <div className="mesures">
            <div><span>Distance totale</span><strong>{km(t.distance_m)}</strong><small>retour au dépôt compris</small></div>
            <div className="gain"><span>Distance économisée</span><strong>{km(gain)}</strong>
              <small>{t.reference_m ? Math.round(gain / t.reference_m * 100) : 0} % de moins que l'ordre d'urgence</small></div>
          </div>}
          <header><h2>Arrêts ordonnés</h2><small>Les paniers à vider passent en premier</small></header>
          {t?.a_vol_d_oiseau && arrets.length > 0 &&
            <p className="note marge">Certains trajets sont calculés à vol d'oiseau : un point est loin des rues connues.</p>}
          <ul>
            {arrets.map((a) => (
              <li key={a.point_id} onClick={() => setId(a.point_id)}
                className={`fiche ${a.point_id === id || a === suivant ? 'choisie' : ''} ${a.statut === 'fait' || !a.point ? 'faite' : ''}`}>
                <div className="etape-ligne">
                  <span className={`numero ${a.statut === 'fait' ? 'normal' : a.point?.etat ?? 'muet'}`}>{a.ordre}</span>
                  <div>
                    <button className="nom" aria-pressed={a.point_id === id}>{a.point?.nom ?? 'Panier retiré'}</button>
                    <span className="mono discret">{a.point && `${nombre(a.point.remplissage, '%')} · ${nombre(a.point.eau, 'cm')} · `}+{km(a.troncon_m)}</span>
                  </div>
                  {a.statut === 'fait' ? <span className="badge normal"><Icone nom="check_circle" />Fait</span>
                    : a.point && <Badge etat={a.point.etat} />}
                </div>
                {enCours && a.point && a.statut !== 'fait' && <BoutonVidange point={a.point} declarer={vider} toujours secondaire={a !== suivant} />}
                {a.statut === 'fait' && a.point?.vidange?.statut === 'en_attente' &&
                  <small>En attente de confirmation par le capteur.</small>}
              </li>
            ))}
            {t && !arrets.length && <li className="vide">Aucun panier à vider. Une tournée sera proposée dès la prochaine alerte.</li>}
          </ul>
          {arrets.length > 0 && <footer>
            {enCours
              ? <button className={`bouton large ${restants.length ? '' : 'principal'}`} disabled={occupe}
                  onClick={() => restants.length ? setFin(true) : terminer()}>Terminer la tournée</button>
              : <button className="bouton principal large" disabled={occupe} onClick={demarrer}><Icone nom="play_arrow" />Démarrer la tournée</button>}
          </footer>}
        </section>
      </div>
      {fin && <Dialogue titre="Terminer la tournée ?" fermer={() => setFin(false)}>
        <p>{restants.length === 1 ? 'Il reste 1 arrêt non fait.' : `Il reste ${restants.length} arrêts non faits.`} Leurs alertes resteront ouvertes.</p>
        <div className="actions"><button className="bouton" onClick={() => setFin(false)}>Continuer la tournée</button>
          <button className="bouton principal" onClick={terminer}>Terminer</button></div>
      </Dialogue>}
    </div>
  )
}
