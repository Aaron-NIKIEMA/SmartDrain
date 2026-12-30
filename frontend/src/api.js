import { useCallback, useEffect, useRef, useState } from 'react'

export async function api(chemin, { methode = 'GET', corps } = {}) {
  let r
  try {
    r = await fetch(`/api${chemin}`, {
      method: methode,
      headers: corps ? { 'Content-Type': 'application/json' } : {},
      body: corps ? JSON.stringify(corps) : undefined,
      signal: AbortSignal.timeout(10000),
    })
  } catch {
    throw new Error('Serveur injoignable. Vérifiez la connexion.')
  }
  if (r.status === 204) return null
  const donnees = await r.json().catch(() => null)
  if (!r.ok) {
    const erreur = new Error(
      typeof donnees?.detail === 'string' ? donnees.detail
        : r.status === 422 ? 'Certaines valeurs saisies ne sont pas valides.'
          : `Erreur du serveur (${r.status}).`)
    erreur.statut = r.status
    throw erreur
  }
  return donnees
}

/** Recharge une adresse toutes les 5 s. En cas de coupure, garde les dernières données. */
export function useDonnees(chemin, periode = 5000) {
  const [etat, setEtat] = useState({ chemin: null, donnees: null, erreur: null })
  const numero = useRef(0)
  const charger = useCallback(async () => {
    const n = ++numero.current
    try {
      const donnees = await api(chemin)
      if (n === numero.current) setEtat({ chemin, donnees, erreur: null })
    } catch (e) {
      if (n === numero.current) {
        setEtat((p) => ({ chemin, donnees: p.chemin === chemin ? p.donnees : null, erreur: e.message }))
      }
    }
  }, [chemin])
  useEffect(() => {
    charger()
    const id = setInterval(charger, periode)
    return () => { clearInterval(id); numero.current++ }
  }, [charger, periode])
  return { donnees: etat.chemin === chemin ? etat.donnees : null, erreur: etat.erreur, charger }
}

export function duree(s) {
  if (s < 60) return `${Math.max(0, Math.round(s))} s`
  if (s < 3600) return `${Math.floor(s / 60)} min`
  if (s < 86400) return `${Math.floor(s / 3600)} h`
  return `${Math.floor(s / 86400)} j`
}
export const heure = (t) => new Date(t * 1000).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
export const km = (m) => m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} km`
export const nombre = (v, unite) =>
  v == null ? '—' : `${Math.round(v)} ${unite}`

const RANG = { vider: 0, surveiller: 1, muet: 2, normal: 3 }
export const parUrgence = (a, b) =>
  RANG[a.etat] - RANG[b.etat]
  || b.alertes.includes('eau') - a.alertes.includes('eau')
  || (b.remplissage ?? -1) - (a.remplissage ?? -1)
