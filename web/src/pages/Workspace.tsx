import { useQuery } from '@tanstack/react-query'
import { Link, NavLink, useParams } from 'react-router-dom'
import { api, type Catalog } from '../api'
import { ProjectContext } from '../ctx'
import { cx, eur0, ratio } from '../lib'
import { useProject, useView } from '../useProject'
import type { View } from '../api'
import BreakTab from './BreakTab'
import ExportTab from './ExportTab'
import PlayersTab from './PlayersTab'
import TeamsTab from './TeamsTab'

const TABS = [
  { id: 'break', label: 'Break' },
  { id: 'joueurs', label: 'Joueurs' },
  { id: 'equipes', label: 'Équipes et groupes' },
  { id: 'export', label: 'Export' },
] as const

// fourchette habituelle de Shaks: total encaissé / valeur des boxes en PYT (hobby-jumbo ≈ ×1,35, value-hanger ≈ ×1,9)
const BAND = [1.35, 1.9]
const SCALE = 2.4

function Gauge({ view }: { view: View }) {
  const fixed = view.mode === 'fixe'
  const r = fixed ? view.totals.ratio_fixe : view.totals.ratio_indicatif
  const total = fixed ? view.totals.fixed_total : view.totals.indicatif_total
  const pos = Math.min(r / SCALE, 1) * 100
  const inBand = r >= BAND[0] && r <= BAND[1]
  return (
    <div className="grid gap-x-8 gap-y-3 md:grid-cols-[auto_1fr] md:items-center">
      <dl className="flex flex-wrap items-end gap-x-8 gap-y-2">
        <div>
          <dt className="text-xs text-ink-soft">Valeur des boxes</dt>
          <dd className="display num text-3xl font-semibold leading-8">{eur0(view.break_value)}</dd>
        </div>
        <div>
          <dt className="text-xs text-ink-soft">{fixed ? 'Si tout part au prix fixé' : 'Prix indicatif cumulé'}</dt>
          <dd className={cx('display num text-3xl font-semibold leading-8', fixed && 'text-fixed')}>
            {eur0(total)} <span className={cx('text-xl', inBand ? 'text-ok' : 'text-ink-soft')}>{ratio(r)}</span>
          </dd>
        </div>
        <div>
          <dt className="text-xs text-ink-soft">Spots</dt>
          <dd className="display num text-3xl font-semibold leading-8">
            {view.totals.spots}
            <span className="ml-1.5 text-sm font-medium text-ink-soft">{view.totals.spots_joueurs} joueurs · {view.totals.spots_equipes} équipes{view.totals.spots_groupes > 0 && ` · ${view.totals.spots_groupes} groupe${view.totals.spots_groupes > 1 ? 's' : ''}`}</span>
          </dd>
        </div>
        {fixed && view.totals.sans_prix > 0 && (
          <div>
            <dt className="text-xs text-ink-soft">Sans prix</dt>
            <dd className="display num text-3xl font-semibold leading-8 text-danger">{view.totals.sans_prix}</dd>
          </div>
        )}
      </dl>
      <div aria-label={`Total ${ratio(r)} de la valeur des boxes`} className="mb-4 min-w-[220px] pt-1">
        <div className="relative h-3 rounded-full bg-tint">
          <div className="absolute inset-y-0 rounded-full bg-ok-fill" style={{ left: `${(BAND[0] / SCALE) * 100}%`, width: `${((BAND[1] - BAND[0]) / SCALE) * 100}%` }} />
          <div className="absolute inset-y-0 left-0 rounded-full bg-accent/70" style={{ width: `${pos}%` }} />
          <div className="absolute -top-1 h-5 w-0.5 bg-ink" style={{ left: `${(1 / SCALE) * 100}%` }} title="Boxes remboursées" />
        </div>
        <div className="num relative mt-1 h-4 text-[11px] text-ink-soft">
          <span className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: `${(1 / SCALE) * 100}%` }}>×1 boxes remboursées</span>
          <span className="absolute hidden -translate-x-1/2 whitespace-nowrap text-ok sm:block" style={{ left: `${(((BAND[0] + BAND[1]) / 2) / SCALE) * 100}%`, top: 14 }}>zone Shaks ×1,35 à ×1,9</span>
        </div>
      </div>
    </div>
  )
}

export default function Workspace() {
  const { id = '', tab = 'break' } = useParams()
  const catalogQ = useQuery({ queryKey: ['catalog'], queryFn: () => api<Catalog>('/catalog'), staleTime: Infinity })
  const { doc, update, flush, reload, state, error, rev } = useProject(id)
  const viewQ = useView(id, rev, !!doc)

  if (error && !doc) {
    return <div className="mx-auto max-w-xl p-8"><p className="text-danger font-bold">{error}</p><Link className="text-accent-strong underline" to="/">Retour aux breaks</Link></div>
  }
  if (!doc || !catalogQ.data) return <div className="p-8 text-ink-soft">Chargement…</div>

  const view = viewQ.data
  return (
    <ProjectContext.Provider value={{ id, doc, view, catalog: catalogQ.data, update, flush, reload, rev }}>
      <div className="min-h-screen">
        <header className="border-b border-line bg-surface">
          <div className="mx-auto max-w-[1400px] px-4 pt-3">
            <div className="flex flex-wrap items-center gap-3">
              <Link to="/" className="rounded px-1 text-sm text-accent-strong hover:underline">← Breaks</Link>
              <input
                aria-label="Nom du break" value={doc.name} maxLength={80}
                onChange={e => update(d => { d.name = e.target.value || 'Sans nom' })}
                className="display min-w-0 flex-1 rounded border border-transparent bg-transparent px-1 text-2xl font-semibold hover:border-line focus:border-line"
              />
              <span aria-live="polite" className={cx('text-xs', state === 'error' ? 'font-bold text-danger' : 'text-ink-soft')}>
                {state === 'saving' ? 'Enregistrement…' : state === 'error' ? `Non enregistré: ${error}` : 'Enregistré'}
              </span>
            </div>
            <div className="py-3">{view ? <Gauge view={view} /> : <div className="h-12 text-ink-soft">Calcul…</div>}</div>
            <nav className="-mb-px flex gap-1 overflow-x-auto" aria-label="Sections">
              {TABS.map(t => (
                <NavLink key={t.id} to={`/p/${id}/${t.id}`}
                  className={({ isActive }) => cx('border-b-2 px-4 py-2 text-sm font-bold whitespace-nowrap', (isActive || (tab === t.id)) ? 'border-accent text-accent-strong' : 'border-transparent text-ink-soft hover:text-ink')}>
                  {t.label}
                </NavLink>
              ))}
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-[1400px] px-3 py-5 sm:px-4">
          {!view ? <p className="text-ink-soft">Calcul en cours…</p> : tab === 'break' ? <BreakTab /> : tab === 'joueurs' ? <PlayersTab /> : tab === 'equipes' ? <TeamsTab /> : <ExportTab />}
        </main>
      </div>
    </ProjectContext.Provider>
  )
}
