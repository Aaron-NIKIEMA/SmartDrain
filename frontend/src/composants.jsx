import { useEffect, useRef } from 'react'
import error from '@material-symbols/svg-400/outlined/error.svg?raw'
import warning from '@material-symbols/svg-400/outlined/warning.svg?raw'
import check_circle from '@material-symbols/svg-400/outlined/check_circle.svg?raw'
import sensors_off from '@material-symbols/svg-400/outlined/sensors_off.svg?raw'
import water_damage from '@material-symbols/svg-400/outlined/water_damage-fill.svg?raw'
import location_on from '@material-symbols/svg-400/outlined/location_on.svg?raw'
import refresh from '@material-symbols/svg-400/outlined/refresh.svg?raw'
import notifications_active from '@material-symbols/svg-400/outlined/notifications_active.svg?raw'
import map from '@material-symbols/svg-400/outlined/map.svg?raw'
import engineering from '@material-symbols/svg-400/outlined/engineering.svg?raw'
import delete_sweep from '@material-symbols/svg-400/outlined/delete_sweep.svg?raw'
import water from '@material-symbols/svg-400/outlined/water.svg?raw'
import route from '@material-symbols/svg-400/outlined/route.svg?raw'
import local_shipping from '@material-symbols/svg-400/outlined/local_shipping.svg?raw'
import play_arrow from '@material-symbols/svg-400/outlined/play_arrow.svg?raw'
import cloud_off from '@material-symbols/svg-400/outlined/cloud_off.svg?raw'
import near_me from '@material-symbols/svg-400/outlined/near_me.svg?raw'
import directions from '@material-symbols/svg-400/outlined/directions.svg?raw'
import add_location_alt from '@material-symbols/svg-400/outlined/add_location_alt.svg?raw'
import { duree } from './api.js'

const ICONES = {
  error, warning, check_circle, sensors_off, water_damage, location_on, refresh,
  notifications_active, map, engineering, delete_sweep, water, add_location_alt,
  cloud_off, near_me, directions, route, local_shipping, play_arrow,
}
export const svg = (nom) => ICONES[nom]
export const Icone = ({ nom }) =>
  <span className="icone" aria-hidden="true" dangerouslySetInnerHTML={{ __html: ICONES[nom] }} />

export const ETATS = {
  vider: { libelle: 'À vider', icone: 'error' },
  surveiller: { libelle: 'À surveiller', icone: 'warning' },
  normal: { libelle: 'Normal', icone: 'check_circle' },
  muet: { libelle: 'Capteur muet', icone: 'sensors_off' },
}
export const Badge = ({ etat }) => (
  <span className={`badge ${etat}`}><Icone nom={ETATS[etat].icone} />{ETATS[etat].libelle}</span>
)

export const TYPES = {
  panier: { libelle: 'Panier à vider', icone: 'delete_sweep', couleur: 'vider' },
  eau: { libelle: "Niveau d'eau élevé", icone: 'water', couleur: 'surveiller' },
  muet: { libelle: 'Capteur muet', icone: 'sensors_off', couleur: 'muet' },
}

export function fraicheur(p, maintenant) {
  if (p.mesure_le == null) return 'aucune mesure reçue'
  const d = duree(maintenant - p.mesure_le)
  if (!p.muet) return `il y a ${d}`
  const repond = p.dernier_contact_le && maintenant - p.dernier_contact_le <= 3 * p.intervalle_s
  return repond ? `mesures invalides depuis ${d}` : `hors ligne depuis ${d}`
}

export function Entete({ titre, detail, charger, children }) {
  return (
    <header className="entete">
      <div><h1>{titre}</h1><span className="mono discret">{detail}</span></div>
      <div className="actions">
        <button className="bouton" onClick={charger}><Icone nom="refresh" />Actualiser</button>
        {children}
      </div>
    </header>
  )
}

export const Coupure = ({ erreur }) =>
  erreur && <p className="bandeau" role="alert"><Icone nom="sensors_off" />{erreur} Les données affichées peuvent être anciennes.</p>

export function Dialogue({ titre, fermer, children }) {
  const ref = useRef()
  useEffect(() => { ref.current.showModal() }, [])
  return (
    <dialog ref={ref} onCancel={(e) => { e.preventDefault(); fermer() }} aria-labelledby="titre-dialogue">
      <h2 id="titre-dialogue">{titre}</h2>
      {children}
    </dialog>
  )
}

export function BoutonVidange({ point, declarer, toujours = false, secondaire = false }) {
  if (point.vidange?.statut === 'en_attente') {
    return <p className="note">Vidange déclarée, en attente de la prochaine mesure.</p>
  }
  if (!toujours && !point.alertes.includes('panier')) return null
  return (
    <>
      {point.vidange?.statut === 'infirmee' &&
        <p className="note forte">Vidange déclarée, mais le capteur mesure toujours un panier plein.</p>}
      <button className={`bouton ${secondaire ? '' : 'principal'}`} onClick={(e) => { e.stopPropagation(); declarer(point) }}>
        <Icone nom="check_circle" />Panier vidé
      </button>
    </>
  )
}
