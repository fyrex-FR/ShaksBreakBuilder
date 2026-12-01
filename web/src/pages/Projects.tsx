import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, post, type ProjectItem } from '../api'
import { Button } from '../ui'

const when = (t: number) => new Date(t * 1000).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

export default function Projects() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const list = useQuery({ queryKey: ['projects'], queryFn: () => api<ProjectItem[]>('/projects') })
  const [name, setName] = useState('')
  const create = useMutation({
    mutationFn: (v: { name: string; from_id?: string; template?: 'nba' | 'vide' }) => post<{ id: string }>('/projects', v),
    onSuccess: r => { void qc.invalidateQueries({ queryKey: ['projects'] }); nav(`/p/${r.id}/break`) },
  })
  const del = useMutation({
    mutationFn: (id: string) => api(`/projects/${id}`, { method: 'DELETE' }),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['projects'] }) },
  })

  return (
    <div className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="display text-4xl font-semibold">Shaks Break Builder</h1>
      <p className="mt-1 max-w-prose text-ink-soft">Compose ton break, vois ce que chaque joueur contient et à combien il part, choisis tes spots, puis exporte le fichier Whatnot.</p>

      <form className="mt-8 flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); if (name.trim()) create.mutate({ name: name.trim(), template: 'vide' }) }}>
        <input aria-label="Nom du nouveau break" placeholder="Nom du break (ex. PYP 25/26 du samedi)" value={name} onChange={e => setName(e.target.value)} maxLength={80}
          className="h-10 min-w-0 flex-1 rounded border border-line bg-surface px-3" />
        <Button type="submit" variant="primary" className="h-10" disabled={!name.trim() || create.isPending}>Nouveau break</Button>
        <Button className="h-10" disabled={!name.trim() || create.isPending} onClick={() => create.mutate({ name: name.trim(), template: 'nba' })}>Partir du break NBA 25-26</Button>
      </form>
      <p className="mt-2 max-w-prose text-xs text-ink-soft">« Nouveau break » démarre vide: tu choisis le sport et les boxes (toute checklist CardVaults). L'autre bouton reprend le break NBA 2025-26 composé avec Xavier (7 produits, 5 374 €).</p>

      <h2 className="display mt-10 text-2xl font-semibold">Mes breaks</h2>
      {list.isLoading && <p className="mt-3 text-ink-soft">Chargement…</p>}
      {list.data?.length === 0 && <p className="mt-3 text-ink-soft">Aucun break pour l'instant. Donne-lui un nom puis choisis tes boxes, dans n'importe quel sport.</p>}
      <ul className="mt-3 divide-y divide-line rounded-lg border border-line bg-surface">
        {list.data?.map(p => (
          <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
            <button onClick={() => nav(`/p/${p.id}/break`)} className="min-w-0 text-left">
              <span className="display block truncate text-xl font-semibold hover:text-accent-strong">{p.name}</span>
              <span className="text-xs text-ink-soft">Modifié le {when(p.updated_at)}</span>
            </button>
            <span className="flex gap-1">
              <Button variant="quiet" onClick={() => create.mutate({ name: `${p.name} (copie)`.slice(0, 80), from_id: p.id })}>Dupliquer</Button>
              <Button variant="danger" onClick={() => { if (confirm(`Supprimer « ${p.name} » ?`)) del.mutate(p.id) }}>Supprimer</Button>
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
