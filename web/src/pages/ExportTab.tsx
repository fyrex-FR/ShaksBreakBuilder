import { useQuery } from '@tanstack/react-query'
import { Fragment } from 'react'
import { api, EXPORT_SORT_DEFAULT, NAME_FORMAT_DEFAULT, type ExportSort, type ExportSpot, type Issue, type NameFormat, type Pin, type SortHow, type Tier, type TierInfo } from '../api'
import { useCtx } from '../ctx'
import { cx, eur0, eur1 } from '../lib'
import { Badge, Button, NumInput, Section, Select } from '../ui'

type BoolKey = { [K in keyof NameFormat]: NameFormat[K] extends boolean ? K : never }[keyof NameFormat]

function Check({ k, label, hint }: { k: BoolKey; label: string; hint?: string }) {
  const { doc, update } = useCtx()
  const fmt = { ...NAME_FORMAT_DEFAULT, ...doc.name_format }
  return (
    <label className="flex min-h-9 cursor-pointer items-center gap-2 text-[13px]" title={hint}>
      <input type="checkbox" checked={fmt[k]} onChange={e => update(d => { d.name_format = { ...NAME_FORMAT_DEFAULT, ...d.name_format, [k]: e.target.checked } })} className="h-4 w-4 accent-[var(--color-accent)]" />
      {label}
    </label>
  )
}

function NameFormatSection({ spots }: { spots: ExportSpot[] }) {
  const { doc, update } = useCtx()
  const fmt = { ...NAME_FORMAT_DEFAULT, ...doc.name_format }
  const changed = (Object.keys(NAME_FORMAT_DEFAULT) as (keyof NameFormat)[]).some(k => fmt[k] !== NAME_FORMAT_DEFAULT[k])
  const example = (kind: ExportSpot['kind']) => spots.filter(s => s.kind === kind).slice(-1)[0]
  return (
    <Section title="Contenu du nom du spot" hint="Coche ce qui apparaît dans le nom de chaque spot. Le nom est limité à 100 caractères par Whatnot: moins d'infos, c'est moins de noms tronqués."
      right={changed ? <Button variant="quiet" onClick={() => update(d => { d.name_format = { ...NAME_FORMAT_DEFAULT } })}>Valeurs par défaut</Button> : undefined}>
      <div className="grid gap-x-10 gap-y-5 md:grid-cols-3">
        <div>
          <h3 className="display mb-1 text-lg font-semibold">Spot joueur</h3>
          <Check k="rc" label="RC (rookie)" />
          <Check k="auto" label="Autos (23xAuto)" />
          <Check k="auto_memo" label="Autos relics (5xAutoRelic)" />
          <Check k="memo" label="Relics (xRelic)" />
          <Check k="case_hit" label="Case hits (14xCaseHit)" />
          <Check k="insert" label="Inserts (30xInsert)" />
          <Check k="base" label="Base" />
          <Check k="ballon" label="Ballon (nominatif ou duo)" />
          <Check k="cartes" label="Nombre total de cartes (82xCartes)" />
        </div>
        <div>
          <h3 className="display mb-1 text-lg font-semibold">Spot équipe et groupe</h3>
          <Check k="agg_label" label="« (équipe entière) » / « (reste de l'équipe) »" />
          <Check k="agg_auto" label="Autos additionnés (35xAuto)" />
          <Check k="agg_case_hit" label="Case hits (6xCaseHit)" />
          <Check k="agg_insert" label="Inserts" />
          <Check k="agg_cartes" label="Nombre total de cartes" />
          <Check k="agg_ballon" label="« + Ballon équipe »" />
        </div>
        <div>
          <h3 className="display mb-1 text-lg font-semibold">Nom de l'équipe</h3>
          <Select label="Nom de l'équipe" value={fmt.team} className="w-56"
            options={[{ value: 'full', label: 'Complet (Dallas Mavericks)' }, { value: 'short', label: 'Court (Mavericks)' }, { value: 'none', label: 'Pas d\'équipe dans le spot joueur' }]}
            onChange={v => update(d => { d.name_format = { ...NAME_FORMAT_DEFAULT, ...d.name_format, team: v } })} />
          <p className="mt-1 text-xs text-ink-soft">Sans équipe, deux joueurs homonymes auraient le même nom: l'export te le signalera.</p>
        </div>
      </div>
      <div className="mt-5 rounded border border-line bg-bg p-3 text-[13px]" aria-label="Exemples de noms">
        <p className="mb-1 text-xs text-ink-soft">Ce que ça donne</p>
        {(['joueur', 'equipe', 'groupe'] as const).map(k => { const s = example(k); return s && <p key={k} className="py-0.5"><Badge>{k === 'joueur' ? 'joueur' : k === 'equipe' ? 'équipe' : 'groupe'}</Badge> {s.name}</p> })}
      </div>
    </Section>
  )
}

const TIER_LABEL: Record<Tier, string> = {
  petit: 'Petits et moyens', groupe: 'Groupes à toi', legende: 'Légendes', rc: 'RC petits et moyens', gros: 'Gros joueurs', star: 'Super stars et gros RC', equipe: 'Spots équipe',
}
const TIER_COLOR: Record<Tier, string> = {
  petit: '#cbd5e1', groupe: '#a78bfa', legende: '#f59e0b', rc: '#38bdf8', gros: '#10b981', star: '#ef4444', equipe: '#64748b',
}

/** Une case par spot, colorée par catégorie, dans l'ordre de passage: on voit si le live vibre ou s'il traîne. */
function Ribbon({ spots }: { spots: ExportSpot[] }) {
  const used = [...new Set(spots.map(s => s.tier))]
  return (
    <div className="mt-4" aria-label="Ruban de l'ordre de passage">
      <p className="mb-1 text-xs text-ink-soft">Ordre de passage, du premier au dernier spot</p>
      <div className="flex flex-wrap gap-px" role="img" aria-label={`${spots.length} spots, du premier au dernier`}>
        {spots.map((s, i) => <span key={`${s.kind}-${s.key}`} title={`${i + 1}. ${s.name}`} style={{ background: TIER_COLOR[s.tier] }} className="h-3.5 w-1.5 rounded-[1px]" />)}
      </div>
      <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-soft">
        {used.map(t => <span key={t} className="flex items-center gap-1.5"><span style={{ background: TIER_COLOR[t] }} className="h-2.5 w-2.5 rounded-sm" />{TIER_LABEL[t]}</span>)}
      </p>
    </div>
  )
}

const SORT_LABEL: Record<SortHow, string> = { equipe: 'Par équipe', prix: 'Prix croissant', prix_desc: 'Prix décroissant', alpha: 'A → Z' }

function useSortCfg(): [ExportSort, (f: (c: ExportSort) => void) => void] {
  const { doc, update } = useCtx()
  const cfg: ExportSort = { ...EXPORT_SORT_DEFAULT, ...doc.export_sort, sort: { ...EXPORT_SORT_DEFAULT.sort, ...doc.export_sort?.sort }, pins: { ...doc.export_sort?.pins }, start: { ...doc.export_sort?.start } }
  const set = (f: (c: ExportSort) => void) => update(d => {
    const c: ExportSort = { ...EXPORT_SORT_DEFAULT, ...d.export_sort, sort: { ...EXPORT_SORT_DEFAULT.sort, ...d.export_sort?.sort }, order: [...(d.export_sort?.order ?? EXPORT_SORT_DEFAULT.order)], overrides: { ...d.export_sort?.overrides }, pins: { ...d.export_sort?.pins }, start: { ...d.export_sort?.start } }
    f(c)
    d.export_sort = c
  })
  return [cfg, set]
}

function SortSection({ tiers, spots }: { tiers: TierInfo[]; spots: ExportSpot[] }) {
  const [cfg, set] = useSortCfg()
  const changed = JSON.stringify({ ...cfg, overrides: {}, pins: {} }) !== JSON.stringify({ ...EXPORT_SORT_DEFAULT })
  const nOv = Object.keys(cfg.overrides).length
  const nPin = Object.keys(cfg.pins).length
  /** Règle le nombre de spots par tour pour que toutes les catégories (hors finale) finissent ensemble, sur des tours d'environ 10 spots.
   *  Une catégorie qui n'entre qu'au spot N a moins de tours pour passer: elle en fait passer plus à chaque tour. */
  const spread = () => set(c => {
    const live = tiers.filter(t => t.pace > 0 && t.n > 0)
    const total = live.reduce((a, t) => a + t.n, 0) || 1
    const win = (t: TierInfo) => Math.max(t.n, total - Math.max(0, (c.start[t.id] ?? 0) - 1))   // spots du live où la catégorie est présente
    const rounds = live.reduce((a, t) => a + t.n * total / win(t), 0) / 10 || 1
    live.forEach(t => { c.pace[t.id] = Math.max(1, Math.round(t.n * total / (rounds * win(t)))) })
  })
  const move = (i: number, dir: -1 | 1) => set(c => { const o = c.order; const j = i + dir; if (j >= 0 && j < o.length) [o[i], o[j]] = [o[j], o[i]] })
  const rule = (t: Tier) => {
    switch (t) {
      case 'petit': return <>Joueurs sous <NumInput label="Seuil gros joueur" value={cfg.big_min} width="w-16" suffix="€" onCommit={n => set(c => { c.big_min = n ?? 10 })} />, hors légendes et RC</>
      case 'groupe': return <>Tes groupes (onglet Équipes et groupes)</>
      case 'legende': return <>Hall of Fame et anciens joueurs retraités</>
      case 'rc': return <>Rookies sous <NumInput label="Seuil gros RC" value={cfg.rc_min} width="w-16" suffix="€" onCommit={n => set(c => { c.rc_min = n ?? 30 })} /></>
      case 'gros': return <>De {cfg.big_min} € à {cfg.star_min} €, hors RC</>
      case 'star': return <>Dès <NumInput label="Seuil super star" value={cfg.star_min} width="w-16" suffix="€" onCommit={n => set(c => { c.star_min = n ?? 100 })} />, et les RC dès {cfg.rc_min} € (gros RC)</>
      default: return <>Un spot par équipe, sans ses joueurs sortis</>
    }
  }
  return (
    <Section title="Ordre de passage" hint="Dans quel ordre les spots sont collés dans Whatnot (le dernier de la liste passe en dernier). Les catégories sont classées automatiquement; déplace-les avec les flèches, change le tri de chacune, ou corrige un spot dans l'aperçu plus bas."
      right={(changed || nOv > 0 || nPin > 0) ? <Button variant="quiet" onClick={() => set(c => { Object.assign(c, JSON.parse(JSON.stringify(EXPORT_SORT_DEFAULT))) })}>Ordre conseillé</Button> : undefined}>
      <div className="mb-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-[13px]">
        <span className="flex items-center gap-2">Ordre <Select label="Mode de tri" value={cfg.mode} className="w-72"
          options={[{ value: 'rythme', label: 'Rythme: catégories mélangées (conseillé)' }, { value: 'tiers', label: 'Par blocs: une catégorie après l\'autre' }, { value: 'prix', label: 'Prix croissant, sans catégories' }]} onChange={v => set(c => { c.mode = v })} /></span>
        {cfg.mode === 'rythme' && <Button variant="secondary" onClick={spread}>Étaler (tout finit ensemble)</Button>}
        {cfg.mode !== 'prix' && <span className="flex items-center gap-2">Spot équipe <Select label="Place du spot équipe" value={cfg.team_spot} className="w-72"
          options={[{ value: 'fin', label: 'À la fin du bloc de son équipe' }, { value: 'debut', label: 'Au début du bloc de son équipe' }, { value: 'part', label: 'Catégorie à part' }]} onChange={v => set(c => { c.team_spot = v })} /></span>}
        {nOv > 0 && <span className="text-ink-soft">{nOv} spot{nOv > 1 ? 's' : ''} changé{nOv > 1 ? 's' : ''} de catégorie</span>}
        {nPin > 0 && <span className="flex items-center gap-2 text-ink-soft">{nPin} spot{nPin > 1 ? 's' : ''} placé{nPin > 1 ? 's' : ''} en premier ou en dernier
          <Button variant="quiet" onClick={() => set(c => { c.pins = {} })}>Retirer</Button></span>}
      </div>
      {cfg.mode !== 'prix' && (
        <ol className="grid gap-1.5">
          {tiers.map((t, i) => (
            <li key={t.id} className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded border border-line bg-bg px-3 py-2">
              <span className="num w-5 text-ink-soft">{i + 1}</span>
              <span style={{ background: TIER_COLOR[t.id] }} className="h-3 w-3 shrink-0 rounded-sm" aria-hidden />
              <span className="flex gap-1">
                <button aria-label={`Monter ${t.label}`} disabled={i === 0} onClick={() => move(i, -1)} className="h-8 w-8 rounded border border-line bg-surface font-bold hover:bg-tint disabled:opacity-30">↑</button>
                <button aria-label={`Descendre ${t.label}`} disabled={i === tiers.length - 1} onClick={() => move(i, 1)} className="h-8 w-8 rounded border border-line bg-surface font-bold hover:bg-tint disabled:opacity-30">↓</button>
              </span>
              <span className="min-w-[11rem] font-bold">{TIER_LABEL[t.id]} <span className="num font-normal text-ink-soft">({t.n})</span></span>
              <span className="flex min-w-[16rem] flex-1 flex-wrap items-center gap-1.5 text-[13px] text-ink-soft">{rule(t.id)}</span>
              {cfg.mode === 'rythme' && (
                <span className="flex items-center gap-1.5 text-[13px]">
                  <NumInput label={`Spots par tour, ${t.label}`} value={cfg.pace[t.id] ?? 0} width="w-14" onCommit={n => set(c => { c.pace[t.id] = Math.max(0, Math.min(50, Math.round(n ?? 0))) })} />
                  <span className="text-ink-soft">{(cfg.pace[t.id] ?? 0) > 0 ? 'par tour' : 'à la fin'}</span>
                  {(cfg.pace[t.id] ?? 0) > 0 && <>
                    <span className="ml-2 text-ink-soft">dès le spot</span>
                    <NumInput label={`Entrée dans les tours, ${t.label}`} value={cfg.start[t.id] ?? 1} width="w-16"
                      onCommit={n => set(c => { const v = Math.round(n ?? 1); if (v > 1) c.start[t.id] = Math.min(5000, v); else delete c.start[t.id] })} />
                  </>}
                </span>
              )}
              <Select label={`Tri de ${t.label}`} value={t.sort} className="h-9 w-40"
                options={(Object.keys(SORT_LABEL) as SortHow[]).map(k => ({ value: k, label: SORT_LABEL[k] }))} onChange={v => set(c => { c.sort[t.id] = v })} />
            </li>
          ))}
        </ol>
      )}
      {cfg.mode === 'prix' && <p className="text-[13px] text-ink-soft">Les spots passent du prix indicatif le plus bas au plus haut, sans regroupement.</p>}
      {cfg.mode === 'rythme' && <p className="mt-3 text-[13px] text-ink-soft">À chaque tour, chaque catégorie fait passer le nombre de spots indiqué (dans l'ordre de la liste), puis on recommence jusqu'à épuisement. Mets 0 pour qu'une catégorie passe en finale. « Dès le spot » retarde l'entrée d'une catégorie (ex. les gros joueurs à partir du spot 150 sur {spots.length}); « Étaler » en tient compte.</p>}
      <Ribbon spots={spots} />
    </Section>
  )
}

export default function ExportTab() {
  const { id, rev, doc, view } = useCtx()
  const q = useQuery({ queryKey: ['export', id, rev], queryFn: () => api<{ spots: ExportSpot[]; issues: Issue[]; tiers: TierInfo[]; config: ExportSort }>(`/projects/${id}/export`) })
  const spots = q.data?.spots ?? []
  const tiers = q.data?.tiers ?? []
  const issues = q.data?.issues ?? []
  const errors = issues.filter(i => i.level === 'error')
  const warnings = issues.filter(i => i.level === 'warning')
  const fixe = doc.mode === 'fixe'
  const href = `/api/projects/${id}/export.csv`
  const [cfg, setCfg] = useSortCfg()

  return (
    <div className="grid gap-5 *:min-w-0">
      <Section title="Fichier pour Whatnot"
        hint="Trois colonnes (nom du spot, prix, description), prêtes à coller dans le tableur de spots personnalisés. Ils sont classés dans l'ordre de passage choisi juste en dessous."
        right={errors.length === 0
          ? <a href={href} className="inline-flex h-10 items-center rounded bg-accent px-4 text-sm font-bold text-on-accent hover:bg-accent-strong">Télécharger le CSV ({spots.length} spots)</a>
          : <span className="inline-flex h-10 items-center rounded bg-tint px-4 text-sm font-bold text-ink-soft">Corrige les erreurs pour exporter</span>}>
        <dl className="flex flex-wrap gap-x-10 gap-y-2">
          <div><dt className="text-xs text-ink-soft">Mode</dt><dd className="font-bold">{fixe ? 'Prix fixe' : `Départ à ${eur0(doc.start_price)}`}</dd></div>
          <div><dt className="text-xs text-ink-soft">Spots</dt><dd className="num font-bold">{spots.length}</dd></div>
          {fixe && <div><dt className="text-xs text-ink-soft">Total des prix fixes</dt><dd className="num font-bold text-fixed">{eur0(view?.totals.fixed_total)}</dd></div>}
        </dl>
        {issues.length > 0 && (
          <ul className="mt-4 grid gap-1.5">
            {errors.slice(0, 12).map((i, k) => <li key={`e${k}`} className="rounded bg-danger-fill px-3 py-1.5 text-[13px] text-danger"><b>{i.message}</b>{i.spot && <> — {i.spot}</>}</li>)}
            {errors.length > 12 && <li className="px-3 text-[13px] text-danger">… et {errors.length - 12} autres erreurs du même type.</li>}
            {warnings.slice(0, 6).map((i, k) => <li key={`w${k}`} className="rounded bg-fixed-fill px-3 py-1.5 text-[13px] text-fixed">{i.message}{i.spot && <> — {i.spot}</>}</li>)}
          </ul>
        )}
        {errors.length > 0 && (
          <p className="mt-3 text-[13px] text-ink-soft">
            {errors.some(e => e.code === 'prix_manquant') && 'Il manque des prix fixes: saisis-les dans Joueurs et Équipes, ou utilise « Pré-remplir ». '}
            <a className="text-accent-strong underline" href={`${href}?force=1`}>Télécharger quand même</a>
          </p>
        )}
      </Section>

      <SortSection tiers={tiers} spots={spots} />

      <NameFormatSection spots={spots} />

      <Section title="Aperçu" hint="Ce qui sera collé dans Whatnot, dans cet ordre. Sur chaque ligne: change la catégorie du spot, ou fais-le passer en premier ou en dernier de sa catégorie, même si le tri le mettait ailleurs (en bleu quand tu l'as changé). Plusieurs spots en dernier gardent entre eux le tri de la catégorie.">
        <div className="max-h-[60vh] overflow-auto">
          <table className="w-full min-w-[760px] border-separate border-spacing-0 text-[13px]">
            <thead><tr className="text-left text-xs text-ink-soft">
              <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 font-normal">#</th>
              <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 font-normal">Spot</th>
              <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 text-right font-normal">Prix</th>
              {cfg.mode !== 'prix' && <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 font-normal">Catégorie</th>}
              <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 font-normal">{cfg.mode === 'prix' ? 'Place' : 'Place dans la catégorie'}</th>
              <th className="sticky top-0 border-b border-line bg-surface py-2 pl-3 font-normal">Description</th>
            </tr></thead>
            <tbody>
              {spots.map((s, i) => (
                <Fragment key={`${s.kind}-${s.key}`}>
                {cfg.mode === 'tiers' && (i === 0 || spots[i - 1].tier !== s.tier) && (
                  <tr><td colSpan={6} className="border-b border-line bg-tint px-2 py-1 text-xs font-bold uppercase tracking-wide text-ink-soft">{TIER_LABEL[s.tier]} · {spots.filter(x => x.tier === s.tier).length}</td></tr>
                )}
                <tr className="align-top">
                  <td className="num border-b border-line py-1.5 pr-2 text-ink-soft"><span style={{ background: TIER_COLOR[s.tier] }} className="mr-1.5 inline-block h-2.5 w-2.5 rounded-sm align-middle" aria-hidden />{i + 1}</td>
                  <td className="border-b border-line py-1.5 pr-2">
                    {s.kind !== 'joueur' && <Badge>{s.kind === 'equipe' ? 'équipe' : 'groupe'}</Badge>} {s.name}
                    {s.name.length > 100 && <Badge tone="fixed">{s.name.length} car.</Badge>}
                  </td>
                  <td className={cx('num border-b border-line py-1.5 pr-2 text-right font-bold', s.missing_price && 'text-danger')}>{s.price == null ? 'manque' : eur1(s.price).replace(',0 ', ' ')}</td>
                  {cfg.mode !== 'prix' && (
                    <td className="border-b border-line py-1 pr-2">
                      <Select label={`Catégorie de ${s.name}`} value={s.tier} className={cx('h-8 w-44 text-xs', s.tier_forced && 'border-accent bg-accent-fill')}
                        options={[...cfg.order].map(t => ({ value: t, label: TIER_LABEL[t] + (t === s.tier_auto ? ' (auto)' : '') }))}
                        onChange={v => setCfg(c => { if (v === s.tier_auto) delete c.overrides[s.ov_key]; else c.overrides[s.ov_key] = v })} />
                    </td>
                  )}
                  <td className="border-b border-line py-1 pr-2">
                    <Select label={`Place de ${s.name}`} value={s.pin ?? 'tri'} className={cx('h-8 w-32 text-xs', s.pin && 'border-accent bg-accent-fill')}
                      options={[{ value: 'tri', label: 'Selon le tri' }, { value: 'debut', label: 'En premier' }, { value: 'fin', label: 'En dernier' }]}
                      onChange={v => setCfg(c => { if (v === 'tri') delete c.pins[s.ov_key]; else c.pins[s.ov_key] = v as Pin })} />
                  </td>
                  <td className="max-w-xs truncate border-b border-line py-1.5 pl-3 text-ink-soft" title={s.description}>{s.description}</td>
                </tr>
                </Fragment>
              ))}
            </tbody>
          </table>
          {spots.length === 0 && <p className="py-6 text-center text-ink-soft">Aucun spot: choisis des joueurs ou des équipes dans les autres onglets.</p>}
        </div>
      </Section>
    </div>
  )
}
