import { Fragment, useState } from 'react'
import type { PlayerRow, Spot, TeamRow } from '../api'
import { useCtx } from '../ctx'
import { cx, eur0, eur1 } from '../lib'
import { Badge, Button, NumInput } from '../ui'

export default function TeamsTab() {
  const { doc, view, update } = useCtx()
  const [open, setOpen] = useState<string | null>(null)
  const fixe = doc.mode === 'fixe'
  const players = view!.players

  const setSpot = (r: PlayerRow, v: Spot) => update(d => {
    const o = (d.players[r.key] ??= {})
    if (v === r.spot_default) delete o.spot; else o.spot = v
    if (o.spot == null && o.price == null) delete d.players[r.key]
  })
  const setTeamPrice = (t: TeamRow, n: number | null) => update(d => {
    if (n == null) delete d.teams[t.team]; else d.teams[t.team] = { price: n }
  })

  return (
    <div className="grid gap-4">
      <p className="max-w-prose text-[13px] text-ink-soft">
        Un spot « reste de l'équipe » regroupe les joueurs de l'équipe qui n'ont pas leur propre spot. Son prix repère est la somme de leurs prix indicatifs.
        Le repère Shaks est le prix d'un spot équipe <em>entier</em> (stars comprises) à son demi-case Stadium, ramené à ton break: il n'est pas comparable au « reste de l'équipe ».
      </p>
      <div className="overflow-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[860px] border-separate border-spacing-0 text-[13px]">
          <thead>
            <tr className="text-left text-xs text-ink-soft">
              {['Équipe', 'Spots joueur', 'Regroupés', 'Cartes', 'Autos', 'CH', 'Prix repère', 'Repère Shaks (équipe entière)', 'Ballon d\'équipe'].map((h, i) => (
                <th key={h} className={cx('sticky top-0 border-b border-line bg-surface px-2 py-2 font-normal', i > 0 && i < 8 && 'text-right')}>{h}</th>
              ))}
              {fixe && <th className="sticky top-0 border-b border-line bg-surface px-2 py-2 text-right font-normal">Prix fixe</th>}
            </tr>
          </thead>
          <tbody>
            {view!.teams.map(t => {
              const grouped = players.filter(p => p.team === t.team && p.spot === 'equipe').sort((a, b) => (b.indicatif ?? 0) - (a.indicatif ?? 0))
              const indiv = players.filter(p => p.team === t.team && p.spot === 'joueur').sort((a, b) => (b.indicatif ?? 0) - (a.indicatif ?? 0))
              const active = t.n_grouped > 0
              return (
                <Fragment key={t.team}>
                  <tr className={cx(!active && 'text-ink-soft')}>
                    <td className="border-b border-line px-2 py-1.5">
                      <button aria-expanded={open === t.team} onClick={() => setOpen(o => (o === t.team ? null : t.team))} className="flex items-center gap-1.5 font-bold hover:text-accent-strong">
                        <span aria-hidden className="w-3 text-ink-soft">{open === t.team ? '▾' : '▸'}</span>{t.team}
                      </button>
                      {!active && <span className="ml-5 block text-[11px]">Pas de spot équipe (tous les joueurs ont leur spot)</span>}
                    </td>
                    <td className="num border-b border-line px-2 text-right">{t.n_individual}</td>
                    <td className="num border-b border-line px-2 text-right font-bold">{t.n_grouped}</td>
                    <td className="num border-b border-line px-2 text-right">{t.cartes}</td>
                    <td className="num border-b border-line px-2 text-right">{t.autos}</td>
                    <td className="num border-b border-line px-2 text-right">{t.case_hits || '·'}</td>
                    <td className="num border-b border-line px-2 text-right font-bold">{active ? eur0(t.indicatif) : '—'}</td>
                    <td className="num border-b border-line px-2 text-right">{t.shaks_ref ? <span title={`${t.shaks_ref.spot}: ${eur0(t.shaks_ref.prix)} chez Shaks`}>{eur0(t.shaks_ref.normalise)}</span> : <span className="text-ink-soft/50">—</span>}</td>
                    <td className="border-b border-line px-2">{t.lots_ballon.length > 0 && <Badge tone="ok" title={t.lots_ballon.join(' | ')}>{t.lots_ballon.length} lot{t.lots_ballon.length > 1 ? 's' : ''}</Badge>}</td>
                    {fixe && (
                      <td className="border-b border-line px-2 text-right">
                        {active ? <NumInput label={`Prix fixe, reste de ${t.team}`} value={t.price} width="w-20" suffix="€" tone={t.price ? 'fixed' : undefined}
                          placeholder={String(Math.round(t.indicatif))} onCommit={n => setTeamPrice(t, n)} /> : <span className="text-ink-soft/40">—</span>}
                      </td>
                    )}
                  </tr>
                  {open === t.team && (
                    <tr><td colSpan={fixe ? 10 : 9} className="border-b border-line bg-bg p-3">
                      <p className="mb-2 text-xs text-ink-soft">Nom du spot: <span className="text-ink">{t.spot_name}</span></p>
                      {t.lots_ballon.length > 0 && <p className="mb-2 text-xs text-ink-soft">Lots ballon d'équipe: {t.lots_ballon.join(' · ')}</p>}
                      <div className="grid gap-4 md:grid-cols-2">
                        <div>
                          <h3 className="display mb-1 text-lg font-semibold">Regroupés ({grouped.length})</h3>
                          <ul className="text-[13px]">
                            {grouped.map(p => (
                              <li key={p.key} className="flex items-center justify-between gap-2 border-t border-line py-1">
                                <span>{p.name} <span className="num text-xs text-ink-soft">{p.cartes} cartes · {p.auto + p.auto_memo} auto</span></span>
                                <span className="flex items-center gap-2"><span className="num text-ink-soft">{eur0(p.indicatif)}</span><Button variant="quiet" className="h-7" onClick={() => setSpot(p, 'joueur')}>Spot joueur</Button></span>
                              </li>
                            ))}
                            {grouped.length === 0 && <li className="text-ink-soft">Personne.</li>}
                          </ul>
                        </div>
                        <div>
                          <h3 className="display mb-1 text-lg font-semibold">Spots joueur ({indiv.length})</h3>
                          <ul className="text-[13px]">
                            {indiv.map(p => (
                              <li key={p.key} className="flex items-center justify-between gap-2 border-t border-line py-1">
                                <span>{p.name}</span>
                                <span className="flex items-center gap-2"><span className="num text-ink-soft">{eur1(p.indicatif)}</span><Button variant="quiet" className="h-7" onClick={() => setSpot(p, 'equipe')}>Regrouper</Button></span>
                              </li>
                            ))}
                            {indiv.length === 0 && <li className="text-ink-soft">Aucun.</li>}
                          </ul>
                        </div>
                      </div>
                    </td></tr>
                  )}
                </Fragment>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
