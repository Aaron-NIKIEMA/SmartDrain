import { useSyncExternalStore } from 'react'
import { api } from './api.js'

/* File des « Panier vidé », gardée dans le téléphone jusqu'à l'envoi.
   Chaque action a un identifiant : un double envoi n'est compté qu'une fois. */

const CLE = 'smartdrain-actions'
export const DELAI_ANNULATION = 8000

export function lire(cle, defaut) {
  try { return JSON.parse(localStorage.getItem(cle)) ?? defaut } catch { return defaut }
}
export function ecrire(cle, valeur) {
  try { localStorage.setItem(cle, JSON.stringify(valeur)); return true } catch { return false }
}

// Une action restée « envoi » vient d'une app fermée en cours d'envoi : on la renvoie.
let actions = lire(CLE, []).map((a) => (a.etat === 'envoi' ? { ...a, etat: 'attente' } : a))
let occupe = false
const abonnes = new Set()

function changer(suivantes) {
  actions = suivantes
  const garde = ecrire(CLE, actions)
  abonnes.forEach((f) => f())
  return garde
}
const marquer = (id, etat) => changer(actions.map((a) => (a.action_id === id ? { ...a, etat } : a)))

export const useActions = () =>
  useSyncExternalStore((f) => { abonnes.add(f); return () => abonnes.delete(f) }, () => actions)

/** Renvoie false si le téléphone n'a pas pu enregistrer l'action. */
export const ajouter = (point) => changer([...actions, {
  action_id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
  point_id: point.id, nom: point.nom, faite_le: Date.now(), etat: 'attente',
}])
export const annuler = (id) => changer(actions.filter((a) => a.action_id !== id || a.etat !== 'attente'))
/** À appeler une fois les données du serveur rechargées. */
export const purger = () => { if (actions.some((a) => a.etat === 'envoyee')) changer(actions.filter((a) => a.etat !== 'envoyee')) }

/** Envoie ce qui peut l'être. Résultat : { envoyees, connexion, refus }. */
export async function envoyer() {
  const bilan = { envoyees: 0, connexion: false, refus: null }
  if (occupe) return bilan
  occupe = true
  try {
    for (const a of actions.filter((x) => x.etat === 'attente' && Date.now() - x.faite_le >= DELAI_ANNULATION)) {
      if (!actions.some((x) => x.action_id === a.action_id)) continue // annulée entre-temps
      marquer(a.action_id, 'envoi')
      try {
        await api(`/points/${a.point_id}/vidange`, {
          methode: 'POST',
          corps: { action_id: a.action_id, age_s: Math.min(7 * 86400, Math.max(0, (Date.now() - a.faite_le) / 1000)) },
        })
        marquer(a.action_id, 'envoyee')
        bilan.envoyees++
      } catch (e) {
        if (e.statut === 404 || e.statut === 422) { // inutile de réessayer
          changer(actions.filter((x) => x.action_id !== a.action_id))
          bilan.refus = `${a.nom} : ${e.message}`
          continue
        }
        marquer(a.action_id, 'attente')
        bilan.connexion = e.statut === 401
        break
      }
    }
  } finally { occupe = false }
  return bilan
}
