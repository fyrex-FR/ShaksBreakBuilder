import type { Doc, PlayerRow } from './api'

/** Affecte un spot à un joueur dans le document. Le choix par défaut n'est pas stocké (seules les exceptions le sont). */
export function applySpot(d: Doc, r: Pick<PlayerRow, 'key' | 'spot_default'>, v: string) {
  const o = (d.players[r.key] ??= {})
  if (v === r.spot_default) delete o.spot
  else o.spot = v as never
  if (o.spot == null && o.price == null) delete d.players[r.key]
}

export function newGroupId(d: Doc): string {
  let id = ''
  do { id = 'g' + Math.random().toString(36).slice(2, 6) } while (d.groups[id])
  return id
}

/** Supprime un groupe: ses joueurs retrouvent leur spot par défaut. */
export function removeGroup(d: Doc, id: string) {
  delete d.groups[id]
  for (const [k, o] of Object.entries(d.players)) {
    if (o.spot === `groupe:${id}`) {
      delete o.spot
      if (o.price == null) delete d.players[k]
    }
  }
}
