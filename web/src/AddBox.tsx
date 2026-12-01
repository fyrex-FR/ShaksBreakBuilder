import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { api, post, type Catalog, type Sport, type SportProduct } from './api'
import { Badge, Button, Select } from './ui'

const fold = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

type Added = { product: string; format: string; label: string }

/** Choix d'une box: n'importe quel sport, n'importe quelle checklist CardVaults. Un produit pas encore connu est importé (quelques secondes). */
export default function AddBox({ catalog, onAdd }: { catalog: Catalog; onAdd: (a: Added) => void }) {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [sport, setSport] = useState('nba')
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const sports = useQuery({ queryKey: ['sports'], queryFn: () => api<Sport[]>('/sports'), enabled: open, staleTime: 3_600_000 })
  const prods = useQuery({ queryKey: ['sport-products', sport], queryFn: () => api<SportProduct[]>(`/sports/${sport}/products?fresh=1`), enabled: open, staleTime: 0 })
  const imp = useMutation({
    mutationFn: (p: SportProduct) => post<{ product: string; label: string; formats: { key: string }[] }>('/products/import', { sport, checklist_id: p.id }),
  })

  const list = useMemo(() => {
    const nq = fold(q.trim())
    return (prods.data ?? []).filter(p => !nq || fold(p.label).includes(nq) || p.year.includes(nq))
  }, [prods.data, q])

  const add = async (p: SportProduct) => {
    setError(null); setBusy(p.id)
    try {
      if (p.product && catalog.products[p.product]) {
        onAdd({ product: p.product, format: catalog.products[p.product].formats[0].key, label: p.label })
        setOpen(false)
      } else {
        const r = await imp.mutateAsync(p)
        await qc.invalidateQueries({ queryKey: ['catalog'] })
        await qc.invalidateQueries({ queryKey: ['sport-products', sport] })
        onAdd({ product: r.product, format: r.formats[0].key, label: r.label })
        setOpen(false)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Import impossible')
    } finally { setBusy(null) }
  }

  if (!open) return <Button onClick={() => setOpen(true)}>Ajouter une box</Button>
  return (
    <div className="rounded-lg border border-line bg-tint p-3" role="region" aria-label="Ajouter une box">
      <div className="flex flex-wrap items-center gap-2">
        <Select label="Sport" value={sport} className="w-52" options={(sports.data ?? [{ key: 'nba', label: 'NBA (Basket)' }]).map(s => ({ value: s.key, label: s.label }))} onChange={v => { setSport(v); setQ('') }} />
        <input aria-label="Chercher un produit" placeholder="Chercher (ex. Prizm, Chrome, 2025)" value={q} onChange={e => setQ(e.target.value)}
          className="h-9 min-w-0 flex-1 rounded border border-line bg-surface px-3 text-[13px]" />
        <Button variant="quiet" onClick={() => setOpen(false)}>Fermer</Button>
      </div>
      {error && <p className="mt-2 text-[13px] font-bold text-danger" role="alert">{error}</p>}
      {sports.isError && <p className="mt-2 text-[13px] text-danger">Liste des sports indisponible (CardVaults ne répond pas).</p>}
      <div className="mt-2 max-h-[340px] overflow-auto rounded border border-line bg-surface">
        {prods.isLoading && <p className="p-3 text-[13px] text-ink-soft">Chargement des produits…</p>}
        {prods.isError && <p className="p-3 text-[13px] text-danger">Produits indisponibles pour ce sport.</p>}
        {prods.data && list.length === 0 && <p className="p-3 text-[13px] text-ink-soft">Aucun produit ne correspond.</p>}
        <ul className="divide-y divide-line">
          {list.map(p => (
            <li key={p.id} className="flex flex-wrap items-center gap-2 px-3 py-2 text-[13px]">
              <span className="min-w-0 flex-1">
                <span className="block font-bold">{p.label}</span>
                <span className="text-xs text-ink-soft">{p.year} · {p.cards} cartes</span>
              </span>
              {p.has_odds ? <Badge tone="ok" title="Cotes Topps connues: les cartes sont comptées selon le format de box">Cotes</Badge> : <Badge tone="estimate" title="Pas de cotes publiées: tous les sets sont comptés dans la box">Sans cotes</Badge>}
              {p.imported && <Badge tone="neutral">Déjà dispo</Badge>}
              <Button variant="primary" disabled={busy !== null} onClick={() => { void add(p) }}>{busy === p.id ? 'Import…' : p.imported ? 'Ajouter' : 'Importer et ajouter'}</Button>
            </li>
          ))}
        </ul>
      </div>
      <p className="mt-2 text-xs text-ink-soft">Les checklists viennent de l'app CardVaults (lecture seule). Importer un produit prend quelques secondes, une seule fois.</p>
    </div>
  )
}
