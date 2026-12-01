import { Fragment, useState } from 'react'
import type { PlayerRow, TeamRow } from '../api'
import { applySpot, newGroupId, removeGroup } from '../assign'
import { useCtx } from '../ctx'
import { cx, eur0, eur1 } from '../lib'
import PrefillBar from '../PrefillBar'
import { Badge, Button, DEBUT_HINT, NumInput, Section } from '../ui'

/** Nom + contenu du joueur dans le break (cartes, autos, case hits, inserts, ballon), identique dans les deux listes du détail équipe. */
function PlayerInfo({ p }: { p: PlayerRow }) {
  const autos = p.auto + p.auto_memo
  const bits = [`${p.cartes} cartes`, `${autos} auto`, p.case_hit > 0 && `${p.case_hit} CH`, p.insert > 0 && `${p.insert} ins`].filter(Boolean)
  return (
    <span>
      {p.name}{' '}
      <span className="num text-xs text-ink-soft">{bits.join(' · ')}</span>
      {p.rookie && <> <Badge tone="accent">RC</Badge></>}
      {p.ballon && <> <Badge tone="ok" title={p.ballon_detail}>{p.ballon === 'nominatif' ? 'Ballon' : p.ballon === 'duo' ? 'Ballon duo' : 'Ballon lot'}</Badge></>}
      {p.debut_only && <> <Badge tone="estimate" title={DEBUT_HINT}>Debut seul</Badge></>}
    </span>
  )
}

export default function TeamsTab() {
  const { doc, view, update } = useCtx()
  const [open, setOpen] = useState<string | null>(null)
  const [groupName, setGroupName] = useState('')
  const fixe = doc.mode === 'fixe'
  const players = view!.players
  const byKey = new Map(players.map(p => [p.key, p]))
  const placed = (p: PlayerRow) => p.spot === 'joueur' || p.spot === 'equipe' || p.spot.startsWith('groupe:')

  const setSpot = (r: PlayerRow, v: string) => update(d => applySpot(d, r, v))
  const setTeamPrice = (t: TeamRow, n: number | null) => update(d => {
    if (n == null) delete d.teams[t.team]; else d.teams[t.team] = { price: n }
  })
  /** Applique un spot à tous les joueurs d'une équipe (ou de toutes) qui ont du contenu; les exclus et à classer restent. */
  const setAll = (team: string | null, v: 'joueur' | 'equipe' | 'defaut') => update(d => {
    players.filter(p => (team === null || p.team === team) && p.team && (placed(p) || v === 'defaut')).forEach(p => applySpot(d, p, v === 'defaut' ? p.spot_default : v))
  })
  const askAll = (v: 'joueur' | 'equipe' | 'defaut', msg: string) => { if (confirm(msg)) setAll(null, v) }

  return (
    <div className="grid gap-5">
      <Section title="Type de break" hint="PYT: chaque équipe est un spot entier. PYP: chaque joueur a son spot. Mix: certaines équipes entières, d'autres joueur par joueur, des joueurs sortis de leur équipe. Ces boutons règlent tout le break d'un coup; tu affines ensuite équipe par équipe ou dans l'onglet Joueurs.">
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => askAll('equipe', 'Mettre TOUTES les équipes en spot entier (PYT) ? Tes choix de spot actuels seront remplacés.')}>Tout en équipes entières (PYT)</Button>
          <Button onClick={() => askAll('joueur', 'Mettre TOUS les joueurs en spot individuel (PYP) ? Tes choix de spot actuels seront remplacés.')}>Tout en spots joueur (PYP)</Button>
          <Button onClick={() => askAll('defaut', `Revenir au mix automatique (joueur si prix indicatif ≥ ${eur0(doc.threshold)}, sinon équipe) ? Tes choix de spot actuels seront remplacés.`)}>Mix selon le seuil</Button>
        </div>
      </Section>

      {fixe
        ? <PrefillBar scope="equipes" onClear={() => { if (confirm('Effacer tous les prix fixes des spots équipe et des groupes ?')) update(d => { d.teams = {}; Object.values(d.groups).forEach(g => { delete g.price }) }) }} />
        : <p className="rounded-lg border border-line bg-surface px-4 py-3 text-[13px] text-ink-soft">Pour fixer les prix des équipes et des groupes, passe en « Prix fixe » dans l'onglet Break.</p>}

      <p className="max-w-prose text-[13px] text-ink-soft">
        « Équipe entière » = aucun joueur de l'équipe n'a son propre spot. « Reste de l'équipe » = certains joueurs en sont sortis. Le repère Shaks est le prix d'un spot équipe <em>entier</em> (stars comprises) à son demi-case Stadium, ramené à ton break: il ne se compare qu'à une équipe entière.
      </p>

      <div className="overflow-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[900px] border-separate border-spacing-0 text-[13px]">
          <thead>
            <tr className="text-left text-xs text-ink-soft">
              {['Équipe', 'Spot équipe', 'Spots joueur', 'Regroupés', 'Cartes', 'Autos', 'CH', 'Prix repère', 'Repère Shaks (entière)', 'Ballon d\'équipe'].map((h, i) => (
                <th key={h} className={cx('sticky top-0 border-b border-line bg-surface px-2 py-2 font-normal', i > 1 && i < 8 && 'text-right')}>{h}</th>
              ))}
              {fixe && <th className="sticky top-0 border-b border-line bg-surface px-2 py-2 text-right font-normal">Prix fixe</th>}
            </tr>
          </thead>
          <tbody>
            {view!.teams.map(t => {
              const mine = players.filter(p => p.team === t.team)
              const grouped = mine.filter(p => p.spot === 'equipe').sort((a, b) => (b.indicatif ?? 0) - (a.indicatif ?? 0))
              const indiv = mine.filter(p => p.spot === 'joueur').sort((a, b) => (b.indicatif ?? 0) - (a.indicatif ?? 0))
              const inGroups = mine.filter(p => p.spot.startsWith('groupe:'))
              const active = t.n_grouped > 0
              return (
                <Fragment key={t.team}>
                  <tr className={cx(!active && 'text-ink-soft')}>
                    <td className="border-b border-line px-2 py-1.5">
                      <button aria-expanded={open === t.team} onClick={() => setOpen(o => (o === t.team ? null : t.team))} className="flex items-center gap-1.5 font-bold hover:text-accent-strong">
                        <span aria-hidden className="w-3 text-ink-soft">{open === t.team ? '▾' : '▸'}</span>{t.team}
                      </button>
                    </td>
                    <td className="border-b border-line px-2">
                      {active ? <Badge tone={t.whole ? 'accent' : 'neutral'}>{t.whole ? 'Entière' : 'Reste de l\'équipe'}</Badge> : <span className="text-[11px]">Pas de spot équipe</span>}
                    </td>
                    <td className="num border-b border-line px-2 text-right">{t.n_individual}</td>
                    <td className="num border-b border-line px-2 text-right font-bold">{t.n_grouped}</td>
                    <td className="num border-b border-line px-2 text-right">{t.cartes}</td>
                    <td className="num border-b border-line px-2 text-right">{t.autos}</td>
                    <td className="num border-b border-line px-2 text-right">{t.case_hits || '·'}</td>
                    <td className="num border-b border-line px-2 text-right font-bold">{active ? eur0(t.indicatif) : '—'}</td>
                    <td className="num border-b border-line px-2 text-right">
                      {t.shaks_ref ? <span title={`${t.shaks_ref.spot}: ${eur0(t.shaks_ref.prix)} chez Shaks`} className={cx(!t.whole && 'text-ink-soft/50')}>{eur0(t.shaks_ref.normalise)}</span> : <span className="text-ink-soft/50">—</span>}
                    </td>
                    <td className="border-b border-line px-2">{t.lots_ballon.length > 0 && <Badge tone="ok" title={t.lots_ballon.join(' | ')}>{t.lots_ballon.length} lot{t.lots_ballon.length > 1 ? 's' : ''}</Badge>}</td>
                    {fixe && (
                      <td className="border-b border-line px-2 text-right">
                        {active ? <NumInput label={`Prix fixe, ${t.team}`} value={t.price} width="w-20" suffix="€" tone={t.price ? 'fixed' : undefined}
                          placeholder={String(Math.round(t.indicatif))} onCommit={n => setTeamPrice(t, n)} /> : <span className="text-ink-soft/40">—</span>}
                      </td>
                    )}
                  </tr>
                  {open === t.team && (
                    <tr><td colSpan={fixe ? 11 : 10} className="border-b border-line bg-bg p-3">
                      <div className="mb-3 flex flex-wrap items-center gap-2">
                        <Button onClick={() => setAll(t.team, 'equipe')}>Toute l'équipe dans le spot équipe</Button>
                        <Button onClick={() => setAll(t.team, 'joueur')}>Tous en spots joueur</Button>
                        <Button variant="quiet" onClick={() => setAll(t.team, 'defaut')}>Remettre par défaut</Button>
                      </div>
                      <p className="mb-2 text-xs text-ink-soft">Nom du spot équipe: <span className="text-ink">{t.spot_name}</span></p>
                      {t.lots_ballon.length > 0 && <p className="mb-2 text-xs text-ink-soft">Lots ballon d'équipe: {t.lots_ballon.join(' · ')}</p>}
                      <div className="grid gap-4 md:grid-cols-2">
                        <div>
                          <h3 className="display mb-1 text-lg font-semibold">Dans le spot équipe ({grouped.length}){grouped.some(p => p.debut_only) && <span className="ml-2 text-xs font-normal text-ink-soft" title={DEBUT_HINT}>dont {grouped.filter(p => p.debut_only).length} Debut seul</span>}</h3>
                          <ul className="text-[13px]">
                            {grouped.map(p => (
                              <li key={p.key} className="flex items-center justify-between gap-2 border-t border-line py-1">
                                <PlayerInfo p={p} />
                                <span className="flex items-center gap-2"><span className="num text-ink-soft">{eur0(p.indicatif)}</span><Button variant="quiet" className="h-7" onClick={() => setSpot(p, 'joueur')}>Sortir en spot joueur</Button></span>
                              </li>
                            ))}
                            {grouped.length === 0 && <li className="text-ink-soft">Personne.</li>}
                          </ul>
                        </div>
                        <div>
                          <h3 className="display mb-1 text-lg font-semibold">Spots joueur ({indiv.length}){indiv.some(p => p.debut_only) && <span className="ml-2 text-xs font-normal text-ink-soft" title={DEBUT_HINT}>dont {indiv.filter(p => p.debut_only).length} Debut seul</span>}</h3>
                          <ul className="text-[13px]">
                            {indiv.map(p => (
                              <li key={p.key} className="flex items-center justify-between gap-2 border-t border-line py-1">
                                <PlayerInfo p={p} />
                                <span className="flex items-center gap-2"><span className="num text-ink-soft">{eur1(p.indicatif)}</span><Button variant="quiet" className="h-7" onClick={() => setSpot(p, 'equipe')}>Remettre dans l'équipe</Button></span>
                              </li>
                            ))}
                            {indiv.length === 0 && <li className="text-ink-soft">Aucun.</li>}
                          </ul>
                          {inGroups.length > 0 && <p className="mt-3 text-xs text-ink-soft">Dans un groupe: {inGroups.map(p => p.name).join(', ')}</p>}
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

      <Section title="Groupes à toi" hint="Un groupe est un spot libre: tu y mets les joueurs que tu veux, de n'importe quelle équipe (les rookies de la classe, des légendes, un duo…). Ajoute les joueurs depuis l'onglet Joueurs: coche-les, puis « Nouveau groupe » ou « Ajouter à un groupe ».">
        <form className="mb-4 flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); const n = groupName.trim(); if (n) { update(d => { d.groups[newGroupId(d)] = { name: n } }); setGroupName('') } }}>
          <input aria-label="Nom du nouveau groupe" placeholder="Nom du groupe (ex. Légendes)" maxLength={60} value={groupName} onChange={e => setGroupName(e.target.value)} className="h-9 w-64 rounded border border-line bg-surface px-3" />
          <Button type="submit" variant="primary" disabled={!groupName.trim()}>Créer le groupe</Button>
        </form>
        {view!.groups.length === 0 && <p className="text-[13px] text-ink-soft">Aucun groupe pour l'instant.</p>}
        <ul className="grid gap-3">
          {view!.groups.map(g => (
            <li key={g.id} className="rounded-lg border border-line p-3">
              <div className="flex flex-wrap items-center gap-2">
                <input aria-label="Nom du groupe" value={doc.groups[g.id]?.name ?? g.name} maxLength={60}
                  onChange={e => update(d => { if (d.groups[g.id]) d.groups[g.id].name = e.target.value || 'Groupe' })}
                  className="display h-9 min-w-0 flex-1 rounded border border-transparent bg-transparent px-1 text-xl font-semibold hover:border-line focus:border-line" />
                <span className="num text-[13px] text-ink-soft">{g.n} joueur{g.n > 1 ? 's' : ''} · {g.cartes} cartes · {g.autos} auto · prix repère <b className="text-ink">{eur0(g.indicatif)}</b></span>
                {fixe && g.n > 0 && <NumInput label={`Prix fixe du groupe ${g.name}`} value={g.price} width="w-20" suffix="€" tone={g.price ? 'fixed' : undefined} placeholder={String(Math.round(g.indicatif))}
                  onCommit={n => update(d => { if (d.groups[g.id]) { if (n == null) delete d.groups[g.id].price; else d.groups[g.id].price = n } })} />}
                <Button variant="danger" onClick={() => { if (g.n === 0 || confirm(`Supprimer le groupe « ${g.name} » ? Ses ${g.n} joueurs retrouvent leur spot par défaut.`)) update(d => removeGroup(d, g.id)) }}>Supprimer</Button>
              </div>
              {g.n === 0
                ? <p className="mt-2 text-[13px] text-ink-soft">Vide: ce groupe n'est pas exporté. Ajoute-y des joueurs depuis l'onglet Joueurs.</p>
                : <ul className="mt-2 flex flex-wrap gap-1.5">
                    {g.members.map(k => {
                      const p = byKey.get(k)
                      return p && (
                        <li key={k} className="flex items-center gap-1 rounded bg-tint py-0.5 pl-2 pr-1 text-[13px]">
                          {p.name} <span className="text-xs text-ink-soft">{p.team.split(' ').slice(-1)[0]}</span>
                          <button aria-label={`Sortir ${p.name} du groupe`} onClick={() => setSpot(p, p.spot_default)} className="h-6 w-6 rounded text-ink-soft hover:bg-danger-fill hover:text-danger">×</button>
                        </li>
                      )
                    })}
                  </ul>}
            </li>
          ))}
        </ul>
      </Section>
    </div>
  )
}
