import { useQuery } from '@tanstack/react-query'
import { Fragment, useMemo, useState } from 'react'
import { api, post, type PlayerDetail, type PlayerRow } from '../api'
import { applySpot, newGroupId } from '../assign'
import { useCtx } from '../ctx'
import { cx, eur0, eur1, int, norm } from '../lib'
import { Badge, Button, NumInput, Select } from '../ui'

type SortKey = 'indicatif' | 'name' | 'team' | 'cartes' | 'auto' | 'spot'
const STATUS_LABEL: Record<string, string> = {
  oui: 'Dans le break', non: 'Pas dans ce format', sans_cote: 'Sans cote (à vérifier)', non_cote: 'Non coté (compté à part)', hors_break: 'Produit absent du break',
}
const TYPE_LABEL: Record<string, string> = { base: 'Base', insert: 'Insert', case_hit: 'Case hit', auto: 'Auto', memo: 'Memo', auto_memo: 'Auto-memo' }

const Cnt = ({ n, tone }: { n: number; tone?: string }) => (n ? <span className={cx('num font-bold', tone)}>{n}</span> : <span className="text-ink-soft/40">·</span>)

function Detail({ r }: { r: PlayerRow }) {
  const { id, rev } = useCtx()
  const q = useQuery({ queryKey: ['detail', id, r.key, rev], queryFn: () => api<PlayerDetail>(`/projects/${id}/players/${r.key}`) })
  if (!q.data) return <p className="p-3 text-ink-soft">Chargement…</p>
  const byProduct = new Map<string, PlayerDetail['cards']>()
  q.data.cards.forEach(c => byProduct.set(c.product, [...(byProduct.get(c.product) ?? []), c]))
  return (
    <div className="grid gap-5 p-3 lg:grid-cols-2">
      <div>
        <h3 className="display mb-1 text-lg font-semibold">Cartes par set</h3>
        {[...byProduct.entries()].map(([prod, cs]) => (
          <div key={prod} className="mb-3">
            <p className="text-xs font-bold text-ink-soft">{prod}</p>
            <ul className="text-[13px]">
              {cs.map(c => (
                <li key={c.set} className={cx('flex items-center justify-between gap-2 border-t border-line py-1', c.status !== 'oui' && 'text-ink-soft')}>
                  <span>{c.set}{c.n > 1 && <span className="num"> ×{c.n}</span>}</span>
                  <span className="flex shrink-0 items-center gap-1.5">
                    <Badge>{TYPE_LABEL[c.type] ?? c.type}</Badge>
                    {c.status !== 'oui' && <Badge tone={c.status === 'non' ? 'neutral' : 'estimate'}>{STATUS_LABEL[c.status]}</Badge>}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div>
        <h3 className="display mb-1 text-lg font-semibold">Spots vendus</h3>
        {q.data.sales.length === 0 ? <p className="text-[13px] text-ink-soft">Jamais vendu seul dans les breaks pris en compte: le prix indicatif est une estimation d'après le nombre de cartes.</p> : (
          <table className="w-full text-[13px]">
            <thead className="text-left text-xs text-ink-soft"><tr><th className="font-normal">Break</th><th className="text-right font-normal">Vendu</th><th className="text-right font-normal">Ramené à ton break</th></tr></thead>
            <tbody>
              {q.data.sales.map((s, i) => (
                <tr key={i} className={cx('border-t border-line', !s.included && 'text-ink-soft line-through')}>
                  <td className="py-1">{s.source} {s.kind === 'mixte' && <Badge>mixte</Badge>}</td>
                  <td className="num text-right">{eur0(s.price)}</td>
                  <td className="num text-right font-bold">{eur1(s.normalise)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {r.ballon_detail && <p className="mt-3 text-[13px]"><span className="font-bold">Ballon:</span> {r.ballon_detail}</p>}
        <p className="mt-3 break-words text-xs text-ink-soft">Nom du spot: <span className="text-ink">{r.spot_name}</span></p>
      </div>
    </div>
  )
}

export default function PlayersTab() {
  const { id, doc, view, update, flush, reload } = useCtx()
  const [q, setQ] = useState('')
  const [team, setTeam] = useState('')
  const [spotF, setSpotF] = useState('')
  const [sel, setSel] = useState<Set<string>>(new Set())
  const [newGroup, setNewGroup] = useState<string | null>(null)
  const [fiab, setFiab] = useState('')
  const [sort, setSort] = useState<{ k: SortKey; dir: 1 | -1 }>({ k: 'indicatif', dir: -1 })
  const [open, setOpen] = useState<string | null>(null)
  const [coef, setCoef] = useState<number | null>(1)
  const [step, setStep] = useState('5')
  const [onlyMissing, setOnlyMissing] = useState(true)
  const [busy, setBusy] = useState(false)
  const [limit, setLimit] = useState(150)

  const players = view!.players
  const counts = useMemo(() => {
    const c: Record<string, number> = { joueur: 0, equipe: 0, exclu: 0, a_classer: 0, groupe: 0 }
    players.forEach(p => { c[p.spot.startsWith('groupe:') ? 'groupe' : p.spot]++ })
    return c
  }, [players])

  const rows = useMemo(() => {
    const nq = norm(q.trim())
    const f = players.filter(p =>
      (!nq || norm(p.name).includes(nq)) && (!team || p.team === team) && (!spotF || (spotF === 'groupe' ? p.spot.startsWith('groupe:') : p.spot === spotF)) && (!fiab || p.fiabilite === fiab))
    const cmp: Record<SortKey, (a: PlayerRow, b: PlayerRow) => number> = {
      indicatif: (a, b) => (a.indicatif ?? -1) - (b.indicatif ?? -1),
      name: (a, b) => a.name.localeCompare(b.name, 'fr'),
      team: (a, b) => a.team.localeCompare(b.team, 'fr') || a.name.localeCompare(b.name, 'fr'),
      cartes: (a, b) => a.cartes - b.cartes,
      auto: (a, b) => a.auto + a.auto_memo - (b.auto + b.auto_memo),
      spot: (a, b) => a.spot.localeCompare(b.spot),
    }
    return [...f].sort((a, b) => sort.dir * cmp[sort.k](a, b) || a.name.localeCompare(b.name, 'fr'))
  }, [players, q, team, spotF, fiab, sort])

  const setSpot = (r: PlayerRow, v: string) => update(d => applySpot(d, r, v))
  const setPrice = (r: PlayerRow, n: number | null) => update(d => {
    const o = (d.players[r.key] ??= {})
    if (n == null) delete o.price; else o.price = n
    if (o.spot == null && o.price == null) delete d.players[r.key]
  })
  const th = (k: SortKey | null, label: string, cls = '', title?: string) => (
    <th scope="col" title={title} className={cx('sticky top-0 z-10 border-b border-line bg-surface px-1.5 py-2 text-left text-xs font-normal text-ink-soft md:px-2', cls)}>
      {k ? (
        <button onClick={() => setSort(s => ({ k, dir: s.k === k ? (s.dir === 1 ? -1 : 1) : (k === 'name' || k === 'team' || k === 'spot' ? 1 : -1) }))}
          className={cx('font-bold hover:text-ink', sort.k === k && 'text-accent-strong')}>
          {label}{sort.k === k ? (sort.dir === 1 ? ' ↑' : ' ↓') : ''}
        </button>
      ) : label}
    </th>
  )
  const fixe = doc.mode === 'fixe'
  const groupOpts = view!.groups.map(g => ({ value: `groupe:${g.id}`, label: `Groupe: ${g.name}` }))
  const selected = players.filter(p => sel.has(p.key))
  const toggle = (k: string) => setSel(s0 => { const n = new Set(s0); if (n.has(k)) n.delete(k); else n.add(k); return n })
  const allShown = rows.slice(0, limit)
  const allChecked = allShown.length > 0 && allShown.every(r => sel.has(r.key))
  const bulk = (v: string) => update(d => { selected.forEach(r => { if (!(v === 'joueur' || v === 'equipe') || r.team) applySpot(d, r, v) }) })
  const bulkNewGroup = () => {
    const name = (newGroup ?? '').trim()
    if (!name) return
    update(d => { const id = newGroupId(d); d.groups[id] = { name }; selected.forEach(r => applySpot(d, r, `groupe:${id}`)) })
    setNewGroup(null)
  }

  const prefill = async () => {
    setBusy(true)
    try {
      await flush()
      await post(`/projects/${id}/prefill`, { coef: coef ?? 1, step: Number(step), only_missing: onlyMissing })
      await reload()
    } finally { setBusy(false) }
  }

  return (
    <div className="grid gap-4">
      {fixe && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-fixed/30 bg-fixed-fill px-4 py-3 text-[13px]">
          <span className="font-bold text-fixed">Prix fixes</span>
          <span className="flex items-center gap-1.5">Pré-remplir avec le prix indicatif × <NumInput label="Coefficient" value={coef} width="w-16" onCommit={setCoef} /></span>
          <span className="flex items-center gap-1.5">arrondi à <Select label="Arrondi" value={step} className="w-20" options={[{ value: '1', label: '1 €' }, { value: '5', label: '5 €' }, { value: '10', label: '10 €' }]} onChange={setStep} /></span>
          <label className="flex items-center gap-1.5"><input type="checkbox" checked={onlyMissing} onChange={e => setOnlyMissing(e.target.checked)} className="h-4 w-4 accent-[var(--color-fixed)]" /> garder mes prix déjà saisis</label>
          <Button variant="primary" onClick={() => { void prefill() }} disabled={busy}>{busy ? 'Calcul…' : 'Pré-remplir'}</Button>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <input type="search" aria-label="Chercher un joueur" placeholder="Chercher un joueur" value={q} onChange={e => setQ(e.target.value)}
          className="h-9 w-56 rounded border border-line bg-surface px-3" />
        <Select label="Équipe" value={team} className="h-9 w-48" options={[{ value: '', label: 'Toutes les équipes' }, ...[...new Set(players.map(p => p.team).filter(Boolean))].sort().map(t => ({ value: t, label: t }))]} onChange={setTeam} />
        <Select label="Fiabilité du prix" value={fiab} className="h-9" options={[{ value: '', label: 'Tous les prix' }, { value: 'vendu', label: 'Vendu (3+)' }, { value: 'peu', label: 'Peu de ventes' }, { value: 'estime', label: 'Estimé' }]} onChange={setFiab} />
        <div className="flex flex-wrap gap-1" role="group" aria-label="Filtrer par spot">
          {([['', 'Tous', players.length], ['joueur', 'Joueur', counts.joueur], ['equipe', 'Équipe', counts.equipe], ['groupe', 'Groupe', counts.groupe], ['exclu', 'Exclu', counts.exclu], ['a_classer', 'À classer', counts.a_classer]] as const).map(([k, l, n]) => (
            ((k !== 'a_classer' && k !== 'groupe') || n > 0) && (
              <button key={k} aria-pressed={spotF === k} onClick={() => setSpotF(k)}
                className={cx('h-9 rounded border px-3 text-[13px] font-bold', spotF === k ? 'border-accent bg-accent-fill text-accent-strong' : 'border-line bg-surface hover:bg-tint')}>
                {l} <span className="num font-normal text-ink-soft">{n}</span>
              </button>
            )
          ))}
        </div>
        {Object.values(doc.players).some(p => p.spot) && (
          <Button variant="quiet" onClick={() => update(d => { Object.keys(d.players).forEach(k => { delete d.players[k].spot; if (d.players[k].price == null) delete d.players[k] }) })}>Annuler mes choix de spot</Button>
        )}
      </div>

      {selected.length > 0 && (
        <div role="region" aria-label="Actions sur la sélection" className="sticky top-2 z-30 flex flex-wrap items-center gap-2 rounded-lg border border-accent bg-accent-fill px-4 py-2.5 text-[13px] shadow-sm">
          <b>{selected.length} sélectionné{selected.length > 1 ? 's' : ''}</b>
          <span className="text-ink-soft">→ mettre en</span>
          <Button onClick={() => bulk('joueur')}>Spot joueur</Button>
          <Button onClick={() => bulk('equipe')}>Spot équipe</Button>
          <Button onClick={() => bulk('exclu')}>Exclu</Button>
          {groupOpts.length > 0 && <Select label="Ajouter à un groupe" value="" className="h-9 w-44" options={[{ value: '', label: 'Ajouter à un groupe…' }, ...groupOpts]} onChange={v => { if (v) bulk(v) }} />}
          {newGroup === null
            ? <Button variant="quiet" onClick={() => setNewGroup('')}>Nouveau groupe…</Button>
            : <form className="flex items-center gap-1.5" onSubmit={e => { e.preventDefault(); bulkNewGroup() }}>
                <input autoFocus aria-label="Nom du groupe" placeholder="Nom du groupe" maxLength={60} value={newGroup} onChange={e => setNewGroup(e.target.value)} className="h-9 w-44 rounded border border-line bg-surface px-2" />
                <Button type="submit" variant="primary" disabled={!newGroup.trim()}>Créer</Button>
                <Button variant="quiet" onClick={() => setNewGroup(null)}>Annuler</Button>
              </form>}
          <Button variant="quiet" className="ml-auto" onClick={() => update(d => selected.forEach(r => applySpot(d, r, r.spot_default)))}>Remettre par défaut</Button>
          <Button variant="quiet" onClick={() => setSel(new Set())}>Tout désélectionner</Button>
        </div>
      )}

      <div className="max-h-[calc(100vh-290px)] min-h-[320px] overflow-auto rounded-lg border border-line bg-surface">
        <table className="w-full border-separate border-spacing-0 text-[13px]">
          <thead>
            <tr>
              <th scope="col" className="sticky left-0 top-0 z-20 min-w-[6.25rem] border-b border-line bg-surface px-1.5 py-2 text-left text-xs font-normal text-ink-soft md:min-w-[11rem] md:px-2">
                <span className="flex items-center gap-1.5">
                  <input type="checkbox" aria-label="Sélectionner les joueurs affichés" checked={allChecked} onChange={() => setSel(s0 => { const n = new Set(s0); allShown.forEach(r => { if (allChecked) n.delete(r.key); else n.add(r.key) }); return n })} className="h-4 w-4 accent-[var(--color-accent)]" />
                  <button onClick={() => setSort(s1 => ({ k: 'name', dir: s1.k === 'name' ? (s1.dir === 1 ? -1 : 1) : 1 }))} className={cx('font-bold hover:text-ink', sort.k === 'name' && 'text-accent-strong')}>Joueur{sort.k === 'name' ? (sort.dir === 1 ? ' ↑' : ' ↓') : ''}</button>
                </span>
              </th>
              {th('team', 'Équipe', 'hidden lg:table-cell')}
              {th('cartes', 'Cartes', 'hidden md:table-cell text-right', 'Cartes différentes du joueur dans les sets que le break peut contenir')}
              {th('auto', 'Auto', 'hidden md:table-cell text-right', 'Autos + auto-memo')}
              {th(null, 'A-Mem', 'hidden xl:table-cell text-right', 'Auto-memo (signature + relique)')}
              {th(null, 'Mem', 'hidden xl:table-cell text-right')}
              {th(null, 'CH', 'hidden md:table-cell text-right', 'Case hits')}
              {th(null, 'Ins', 'hidden xl:table-cell text-right', 'Inserts')}
              {th(null, 'Stad.', 'hidden xl:table-cell text-right', 'Cartes Stadium Club, comptées à part (pas de cote pour la mega)')}
              {th(null, 'Ballon', 'hidden md:table-cell')}
              {th(null, 'Vendu (médiane)', 'hidden md:table-cell text-right', 'Prix médian des spots vendus ramené à la valeur du break, et nombre de ventes')}
              {th('indicatif', 'Indicatif', 'text-right', 'Médiane si 3 ventes ou plus; estimation par nombre de cartes sinon')}
              {th('spot', 'Spot')}
              {fixe && th(null, 'Prix fixe', 'text-right')}
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, limit).map(r => {
              const manual = doc.players[r.key]
              return (
                <Fragment key={r.key}>
                  <tr className={cx('hover:bg-accent-fill/40', r.spot === 'exclu' && 'text-ink-soft')}>
                    <td className="sticky left-0 z-[5] border-b border-line bg-surface px-2 py-1.5">
                      <span className="flex items-center gap-1.5">
                      <input type="checkbox" aria-label={`Sélectionner ${r.name}`} checked={sel.has(r.key)} onChange={() => toggle(r.key)} className="h-4 w-4 shrink-0 accent-[var(--color-accent)]" />
                      <button aria-expanded={open === r.key} onClick={() => setOpen(o => (o === r.key ? null : r.key))} className="flex items-center gap-1.5 text-left font-bold hover:text-accent-strong">
                        <span aria-hidden className="w-3 text-ink-soft">{open === r.key ? '▾' : '▸'}</span>
                        <span>{r.name}</span>
                        {r.rookie && <Badge tone="accent">RC</Badge>}
                      </button>
                      </span>
                      {!r.team && <span className="ml-11 block text-[11px] text-danger">Équipe manquante</span>}
                    </td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 text-ink-soft lg:table-cell">{r.team}</td>
                    <td className="num hidden border-b border-line px-1.5 md:px-2 text-right md:table-cell">{int(r.cartes)}</td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 text-right md:table-cell"><Cnt n={r.auto + r.auto_memo} /></td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 text-right xl:table-cell"><Cnt n={r.auto_memo} /></td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 text-right xl:table-cell"><Cnt n={r.memo} /></td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 text-right md:table-cell"><Cnt n={r.case_hit} /></td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 text-right xl:table-cell"><Cnt n={r.insert} /></td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 text-right text-ink-soft xl:table-cell"><Cnt n={r.nc_total} tone="text-ink-soft" /></td>
                    <td className="hidden border-b border-line px-1.5 md:px-2 md:table-cell">
                      {r.ballon && <Badge tone={r.ballon === 'nominatif' ? 'ok' : 'neutral'} title={r.ballon_detail}>{r.ballon === 'nominatif' ? 'Nominatif' : r.ballon === 'duo' ? 'Duo' : 'Lot 3+'}</Badge>}
                    </td>
                    <td className="num hidden border-b border-line px-1.5 md:px-2 text-right md:table-cell" title={r.prix.n ? `moyenne ${eur1(r.prix.mean)} · min ${eur1(r.prix.min)} · max ${eur1(r.prix.max)} · ${r.prix.n_pyp} PYP complets` : 'Jamais vendu seul'}>
                      {r.prix.n ? <>{eur0(r.prix.median)} <span className="text-xs text-ink-soft">×{r.prix.n}</span></> : <span className="text-ink-soft/50">—</span>}
                    </td>
                    <td className={cx('num border-b border-line px-1.5 md:px-2 text-right font-bold', r.fiabilite === 'estime' && 'text-estimate')} title={r.fiabilite === 'estime' ? 'Estimation d\'après le nombre de cartes' : r.fiabilite === 'peu' ? 'Moins de 3 ventes' : undefined}>
                      {r.fiabilite === 'estime' && '~'}{eur0(r.indicatif)}
                    </td>
                    <td className="border-b border-line px-1.5 md:px-2">
                      <Select label={`Spot de ${r.name}`} value={r.spot} className={cx('w-[4.5rem] md:w-24', manual?.spot && 'border-accent bg-accent-fill font-bold')}
                        options={r.spot === 'a_classer'
                          ? [{ value: 'a_classer', label: 'À classer', disabled: true }, { value: 'exclu', label: 'Exclu' }, ...groupOpts]
                          : [{ value: 'joueur', label: 'Joueur' }, { value: 'equipe', label: 'Équipe' }, { value: 'exclu', label: 'Exclu' }, ...groupOpts]}
                        onChange={v => { if (v !== 'a_classer') setSpot(r, v) }} />
                    </td>
                    {fixe && (
                      <td className="border-b border-line px-1.5 md:px-2 text-right">
                        {r.spot === 'joueur'
                          ? <NumInput label={`Prix fixe de ${r.name}`} value={r.price} width="w-14 md:w-20" suffix="€" suffixClass="hidden md:inline" tone={r.price ? 'fixed' : undefined}
                              placeholder={r.indicatif ? String(Math.round(r.indicatif)) : ''} onCommit={n => setPrice(r, n)} />
                          : <span className="text-ink-soft/40">—</span>}
                      </td>
                    )}
                  </tr>
                  {open === r.key && (
                    <tr><td colSpan={fixe ? 14 : 13} className="border-b border-line bg-bg"><Detail r={r} /></td></tr>
                  )}
                </Fragment>
              )
            })}
          </tbody>
        </table>
        {rows.length === 0 && <p className="p-6 text-center text-ink-soft">Aucun joueur ne correspond à ces filtres.</p>}
      </div>
      <div className="flex items-center justify-between text-xs text-ink-soft">
        <span>{Math.min(limit, rows.length)} sur {rows.length} joueurs affichés</span>
        {rows.length > limit && <Button onClick={() => setLimit(l => l + 150)}>Afficher 150 de plus</Button>}
      </div>
    </div>
  )
}
