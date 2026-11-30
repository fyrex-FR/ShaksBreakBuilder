import { useQuery } from '@tanstack/react-query'
import { api, type ExportSpot, type Issue } from '../api'
import { useCtx } from '../ctx'
import { cx, eur0, eur1 } from '../lib'
import { Badge, Section } from '../ui'

export default function ExportTab() {
  const { id, rev, doc, view } = useCtx()
  const q = useQuery({ queryKey: ['export', id, rev], queryFn: () => api<{ spots: ExportSpot[]; issues: Issue[] }>(`/projects/${id}/export`) })
  const spots = q.data?.spots ?? []
  const issues = q.data?.issues ?? []
  const errors = issues.filter(i => i.level === 'error')
  const warnings = issues.filter(i => i.level === 'warning')
  const fixe = doc.mode === 'fixe'
  const href = `/api/projects/${id}/export.csv`

  return (
    <div className="grid gap-5">
      <Section title="Fichier pour Whatnot"
        hint="Trois colonnes (nom du spot, prix, description), prêtes à coller dans le tableur de spots personnalisés. Les spots sont classés du moins au plus désirable."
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

      <Section title="Aperçu" hint="Ce qui sera collé dans Whatnot, dans cet ordre.">
        <div className="max-h-[60vh] overflow-auto">
          <table className="w-full min-w-[640px] border-separate border-spacing-0 text-[13px]">
            <thead><tr className="text-left text-xs text-ink-soft">
              <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 font-normal">#</th>
              <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 font-normal">Spot</th>
              <th className="sticky top-0 border-b border-line bg-surface py-2 pr-2 text-right font-normal">Prix</th>
              <th className="sticky top-0 border-b border-line bg-surface py-2 pl-3 font-normal">Description</th>
            </tr></thead>
            <tbody>
              {spots.map((s, i) => (
                <tr key={`${s.kind}-${s.key}`} className="align-top">
                  <td className="num border-b border-line py-1.5 pr-2 text-ink-soft">{i + 1}</td>
                  <td className="border-b border-line py-1.5 pr-2">
                    {s.kind !== 'joueur' && <Badge>{s.kind === 'equipe' ? 'équipe' : 'groupe'}</Badge>} {s.name}
                    {s.name.length > 100 && <Badge tone="fixed">{s.name.length} car.</Badge>}
                  </td>
                  <td className={cx('num border-b border-line py-1.5 pr-2 text-right font-bold', s.missing_price && 'text-danger')}>{s.price == null ? 'manque' : eur1(s.price).replace(',0 ', ' ')}</td>
                  <td className="max-w-xs truncate border-b border-line py-1.5 pl-3 text-ink-soft" title={s.description}>{s.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {spots.length === 0 && <p className="py-6 text-center text-ink-soft">Aucun spot: choisis des joueurs ou des équipes dans les autres onglets.</p>}
        </div>
      </Section>
    </div>
  )
}
