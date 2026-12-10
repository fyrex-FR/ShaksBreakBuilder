export interface NameFormat {
  team: 'full' | 'short' | 'none'
  rc: boolean; auto: boolean; auto_memo: boolean; memo: boolean; case_hit: boolean; insert: boolean; base: boolean; ballon: boolean; cartes: boolean
  agg_label: boolean; agg_auto: boolean; agg_case_hit: boolean; agg_insert: boolean; agg_cartes: boolean; agg_ballon: boolean
}
export const NAME_FORMAT_DEFAULT: NameFormat = {
  team: 'full', rc: true, auto: true, auto_memo: true, memo: true, case_hit: true, insert: true, base: true, ballon: true, cartes: false,
  agg_label: true, agg_auto: true, agg_case_hit: true, agg_insert: false, agg_cartes: false, agg_ballon: true,
}

export type Spot = 'joueur' | 'equipe' | 'exclu' | `groupe:${string}`
export type SpotEff = Spot | 'a_classer'

export interface Line { product: string; format: string; qty: number; unit_price: number }
export interface Doc {
  name: string
  lines: Line[]
  sources: string[]
  sources_off?: string[]
  mode: 'pdd' | 'fixe'
  start_price: number
  threshold: number
  no_mult_below: number
  set_types: Record<string, string>
  players: Record<string, { spot?: Spot; price?: number }>
  teams: Record<string, { price?: number }>
  groups: Record<string, { name: string; price?: number }>
  name_format: NameFormat
  export_sort: ExportSort
}

export interface Sport { key: string; label: string; page_icon?: string }
export interface SportProduct { id: string; product: string | null; label: string; year: string; cards: number; has_odds: boolean; imported: boolean; builtin: boolean }

export interface Catalog {
  season: string
  products: Record<string, { label: string; short: string; has_odds: boolean; sport?: string; year?: string; formats: { key: string; label: string }[] }>
  sets: { product: string; set: string; type: string; type_cardvaults: string; cards: number; groups: string[] | null; note: string }[]
  teams: string[]
  default_break: Line[]
  types: string[]
}

export interface Prix { n: number; n_pyp: number; n_mixtes: number; median: number | null; mean: number | null; min: number | null; max: number | null; median_pyp: number | null; sources: string[] }
export interface PlayerRow {
  key: string; name: string; team: string; rookie: boolean
  cartes: number; base: number; insert: number; case_hit: number; auto: number; memo: number; auto_memo: number
  sans_cote: number
  debut: number; debut_only: boolean
  par_produit: Record<string, number>
  ballon: 'nominatif' | 'duo' | 'groupe' | null; ballon_detail: string
  prix: Prix; indicatif: number | null; fiabilite: 'vendu' | 'peu' | 'estime' | 'modele'; sales_ok?: boolean
  spot: SpotEff; spot_default: SpotEff; price: number | null; spot_name: string
}
export interface TeamRow {
  team: string; whole: boolean; n_players: number; n_individual: number; n_grouped: number; cartes: number; autos: number; case_hits: number
  indicatif: number; team_cards: number; lots_ballon: string[]
  shaks_ref: { spot: string; prix: number; normalise: number } | null
  price: number | null; spot_name: string; description: string
}
export interface GroupRow {
  id: string; name: string; n: number; cartes: number; autos: number; case_hits: number; indicatif: number
  teams: string[]; price: number | null; spot_name: string; description: string; members: string[]
}
export interface SourceRow { id: string; name: string; kind: 'pyp' | 'mixte'; composition: string; base: number; n: number; included: boolean }
export interface View {
  name: string; break_value: number; formats: Record<string, string[]>; has_sales: boolean
  mode: 'pdd' | 'fixe'; start_price: number; threshold: number; no_mult_below: number
  sources: SourceRow[]; players: PlayerRow[]; teams: TeamRow[]; groups: GroupRow[]
  totals: { spots_joueurs: number; spots_equipes: number; spots_groupes: number; spots: number; indicatif_total: number; ratio_indicatif: number; fixed_total: number; ratio_fixe: number; sans_prix: number; a_classer: number }
}
export interface PlayerDetail {
  key: string; name: string
  cards: { product: string; set: string; n: number; type: string; status: string; groups: string[] | null }[]
  sales: { source: string; kind: string; label: string; price: number; normalise: number; included: boolean }[]
}
export type Tier = 'petit' | 'groupe' | 'legende' | 'rc' | 'gros' | 'star' | 'equipe'
export type SortHow = 'equipe' | 'prix' | 'prix_desc' | 'alpha'
export interface ExportSort {
  mode: 'rythme' | 'tiers' | 'prix'; order: Tier[]; sort: Record<string, SortHow>; pace: Record<string, number>; big_min: number; star_min: number; rc_min: number
  team_spot: 'fin' | 'debut' | 'part'; overrides: Record<string, Tier>; pins: Record<string, Pin>; start: Record<string, number>
}
export type Pin = 'debut' | 'fin'
export const EXPORT_SORT_DEFAULT: ExportSort = {
  mode: 'rythme', order: ['petit', 'groupe', 'legende', 'rc', 'gros', 'star'],
  sort: { petit: 'equipe', groupe: 'prix', legende: 'prix', rc: 'prix', gros: 'prix', star: 'prix', equipe: 'equipe' },
  pace: { petit: 6, groupe: 1, legende: 2, rc: 1, gros: 1, star: 0, equipe: 1 },
  big_min: 10, star_min: 100, rc_min: 30, team_spot: 'fin', overrides: {}, pins: {}, start: {},
}
export interface TierInfo { id: Tier; label: string; n: number; sort: SortHow; pace: number; start: number }
export interface ExportSpot {
  kind: 'joueur' | 'equipe' | 'groupe'; key: string; name: string; description: string; price: number | null; rank: number; missing_price: boolean
  team: string; tier: Tier; tier_auto: Tier; tier_forced: boolean; ov_key: string; pin: Pin | null
}
export interface Issue { level: 'error' | 'warning'; code: string; spot: string; message: string }
export interface ProjectItem { id: string; name: string; created_at: number; updated_at: number }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) { super(message); this.status = status }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api${path}`, {
    credentials: 'same-origin',
    ...init,
    headers: { ...(init?.body ? { 'content-type': 'application/json' } : {}), ...init?.headers },
  })
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail) } catch { /* corps vide */ }
    throw new ApiError(r.status, msg)
  }
  return r.json() as Promise<T>
}

export const post = <T,>(path: string, body: unknown) => api<T>(path, { method: 'POST', body: JSON.stringify(body) })
export const put = <T,>(path: string, body: unknown) => api<T>(path, { method: 'PUT', body: JSON.stringify(body) })
