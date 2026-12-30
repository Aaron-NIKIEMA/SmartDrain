import { useState } from 'react'
import { duree, nombre, useDonnees } from './api.js'
import { Badge, BoutonVidange, Coupure, Entete, Icone, TYPES } from './composants.jsx'

export default function Alertes({ points, ouvertes, declarer, rafraichir }) {
  const [statut, setStatut] = useState('ouvertes')
  const resolues = useDonnees('/alertes?statut=resolues')
  const source = statut === 'ouvertes' ? ouvertes : resolues
  const d = source.donnees
  const comptes = ouvertes.donnees
  const parId = Object.fromEntries((points.donnees?.points ?? []).map((p) => [p.id, p]))

  return (
    <>
      <Entete titre="Alertes" charger={() => { rafraichir(); resolues.charger() }}
        detail={comptes ? `${comptes.nb_ouvertes} ouverte${comptes.nb_ouvertes > 1 ? 's' : ''} · ${comptes.nb_resolues} résolue${comptes.nb_resolues > 1 ? 's' : ''}` : 'Chargement…'} />
      <Coupure erreur={source.erreur} />
      <div className="contenu">
        <div className="filtres">
          {[['ouvertes', 'Ouvertes', comptes?.nb_ouvertes], ['resolues', 'Résolues', comptes?.nb_resolues]].map(([cle, nom, n]) =>
            <button key={cle} aria-pressed={statut === cle} className={`bouton ${statut === cle ? 'principal' : ''}`}
              onClick={() => setStatut(cle)}>{nom} <span className="mono">({n ?? '…'})</span></button>)}
        </div>
        <ul className="alertes">
          {d?.alertes.map((a) => {
            const type = TYPES[a.type]
            const p = parId[a.point_id]
            return (
              <li key={a.id}>
                <span className={`type texte-${type.couleur}`}><Icone nom={type.icone} /><b>{type.libelle}</b></span>
                <div className="sujet">
                  <strong>{a.nom}</strong> <span className="mono discret">#{a.code}</span>
                  <small>{statut === 'resolues' ? a.motif
                    : p && p.mesure_le == null ? 'Aucune mesure reçue'
                    : p && `${p.muet ? 'Dernières valeurs : ' : ''}remplissage ${nombre(p.remplissage, '%')} · eau ${nombre(p.eau, 'cm')}`}</small>
                </div>
                <div className="suite">
                  <span className="mono">{statut === 'resolues'
                    ? `résolue il y a ${duree(d.maintenant - a.resolue_le)}` : `depuis ${duree(d.maintenant - a.ouverte_le)}`}</span>
                  {statut === 'ouvertes' && p && <Badge etat={p.etat} />}
                </div>
                {statut === 'ouvertes' && a.type === 'panier' && p &&
                  <div className="geste"><BoutonVidange point={p} declarer={declarer} /></div>}
              </li>
            )
          })}
          {d && !d.alertes.length && <li className="vide">
            {statut === 'ouvertes' ? 'Aucune alerte ouverte.' : 'Aucune alerte résolue pour le moment.'}</li>}
        </ul>
      </div>
    </>
  )
}
