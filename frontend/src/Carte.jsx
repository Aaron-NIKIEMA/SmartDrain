import { useEffect, useMemo, useRef, useState } from 'react'
import { MapContainer, Marker, ScaleControl, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import { Link } from 'react-router-dom'
import { heure, nombre, parUrgence } from './api.js'
import { Badge, BoutonVidange, Coupure, Entete, ETATS, fraicheur, Icone, svg } from './composants.jsx'

export const CENTRE = [12.3686, -1.5235]
export const Fond = () => (
  <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={19}
    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' />
)

// Seuls l'état, un nombre arrondi et une icône locale entrent dans ce HTML.
const marqueur = (etat, texte, choisi) => L.divIcon({
  className: '', iconSize: [76, 28], iconAnchor: [38, 14],
  html: `<span class="marqueur ${etat} ${choisi ? 'choisi' : ''}">${svg(ETATS[etat].icone)}${texte}</span>`,
})

function Repere({ p, choisi, choisir }) {
  const texte = p.etat === 'muet' ? 'Muet' : nombre(p.remplissage, '%')
  const icon = useMemo(() => marqueur(p.etat, texte, choisi), [p.etat, texte, choisi])
  return <Marker position={[p.lat, p.lon]} icon={icon} zIndexOffset={choisi ? 1000 : p.etat === 'vider' ? 500 : 0}
    title={`${p.nom} : ${ETATS[p.etat].libelle}`} eventHandlers={{ click: () => choisir(p.id) }} />
}

function Vue({ points, choisi }) {
  const carte = useMap()
  const cadre = useRef(false)
  useEffect(() => {
    if (cadre.current || !points.length) return
    cadre.current = true
    carte.fitBounds(points.map((p) => [p.lat, p.lon]), { padding: [24, 24], maxZoom: 16 })
  }, [points, carte])
  useEffect(() => {
    if (choisi) carte.panTo([choisi.lat, choisi.lon])
  }, [choisi?.id, carte])
  useEffect(() => {
    const o = new ResizeObserver(() => carte.invalidateSize())
    o.observe(carte.getContainer())
    return () => o.disconnect()
  }, [carte])
  return null
}

const Synthese = ({ titre, valeur, detail, etat }) => (
  <div className="synthese"><div><span>{titre}</span><p><strong>{valeur}</strong> {detail}</p></div><Badge etat={etat} /></div>
)

export default function Carte({ points, ouvertes, declarer, rafraichir }) {
  const [id, setId] = useState(null)
  const liste = useMemo(() => [...(points.donnees?.points ?? [])].sort(parUrgence), [points.donnees])
  const maintenant = points.donnees?.maintenant
  const choisi = liste.find((p) => p.id === id)
  const nbVider = liste.filter((p) => p.etat === 'vider').length
  const nbMuets = liste.filter((p) => p.muet).length

  return (
    <div className="page-carte">
      <Entete titre="Carte des paniers" charger={rafraichir}
        detail={maintenant ? `${liste.length} points suivis · ${heure(maintenant)}` : 'Chargement…'}>
        <Link className="bouton principal" to="/tournee"><Icone nom="local_shipping" />Préparer une tournée</Link>
      </Entete>
      <Coupure erreur={points.erreur} />
      <section className="syntheses" aria-label="Synthèse">
        <Synthese titre="Paniers à vider" valeur={nbVider} detail="intervention urgente" etat="vider" />
        <Synthese titre="Alertes actives" valeur={ouvertes.donnees?.nb_ouvertes ?? '—'} detail="en attente" etat="surveiller" />
        <Synthese titre="Capteurs muets" valeur={nbMuets} detail="sans mesure récente" etat="muet" />
      </section>
      <div className="corps">
        <div className="cadre-carte">
          <MapContainer center={CENTRE} zoom={14} zoomControl>
            <Fond />
            <ScaleControl imperial={false} position="bottomright" />
            {liste.map((p) => <Repere key={p.id} p={p} choisi={p.id === id} choisir={setId} />)}
            <Vue points={liste} choisi={choisi} />
          </MapContainer>
          <div className="legende">
            {Object.entries(ETATS).map(([e, { libelle, icone }]) =>
              <span key={e} className={`texte-${e}`}><Icone nom={icone} /><b>{libelle}</b></span>)}
          </div>
        </div>
        <section className="panneau" aria-label="Paniers par urgence">
          <header><h2>Paniers par urgence</h2><small>Triés du plus critique au plus stable</small></header>
          <ul>
            {liste.map((p) => (
              <li key={p.id} className={`fiche ${p.id === id ? 'choisie' : ''}`} onClick={() => setId(p.id)}>
                <div className="ligne">
                  <button className="nom" aria-pressed={p.id === id}>{p.nom}</button><Badge etat={p.etat} />
                </div>
                <span className="mono discret">{maintenant && fraicheur(p, maintenant)}</span>
                <div className="ligne"><span>{p.muet ? 'Dernier remplissage connu' : 'Remplissage'}</span>
                  <b className="mono">{nombre(p.remplissage, '%')}</b></div>
                <div className="jauge"><i className={p.etat} style={{ width: `${p.remplissage ?? 0}%` }} /></div>
                <div className="ligne"><span>Hauteur d'eau{p.alertes.includes('eau') && ' (élevée)'}</span>
                  <span className="mono">{nombre(p.eau, 'cm')}</span></div>
                <BoutonVidange point={p} declarer={declarer} />
              </li>
            ))}
            {points.donnees && !liste.length && <li className="vide">Aucun panier. Ajoutez-en un depuis « Points ».</li>}
          </ul>
        </section>
      </div>
    </div>
  )
}
