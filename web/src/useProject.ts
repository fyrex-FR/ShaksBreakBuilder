import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, put, type Doc, type View } from './api'

export type SaveState = 'saved' | 'saving' | 'error'

/** Document du projet (état modifiable) avec enregistrement automatique (300 ms après la dernière modification). */
export function useProject(id: string) {
  const [doc, setDoc] = useState<Doc | null>(null)
  const [rev, setRev] = useState(0) // incrémenté après chaque enregistrement: relance le calcul de la vue
  const [state, setState] = useState<SaveState>('saved')
  const [error, setError] = useState<string | null>(null)
  const latest = useRef<Doc | null>(null)
  const timer = useRef<number | undefined>(undefined)
  const inflight = useRef(false)
  const dirty = useRef(false)

  const load = useCallback(async () => {
    const p = await api<{ doc: Doc }>(`/projects/${id}`)
    latest.current = p.doc
    setDoc(p.doc)
    setRev(r => r + 1)
  }, [id])

  useEffect(() => {
    latest.current = null
    setDoc(null)
    load().catch(e => setError(String(e.message ?? e)))
    return () => window.clearTimeout(timer.current)
  }, [load])

  const flush = useCallback(async () => {
    window.clearTimeout(timer.current)
    if (inflight.current) { dirty.current = true; return }
    inflight.current = true
    try {
      do {
        dirty.current = false
        setState('saving')
        await put(`/projects/${id}`, latest.current)
      } while (dirty.current)
      setError(null)
      setState('saved')
      setRev(r => r + 1)
    } catch (e) {
      setState('error')
      setError(e instanceof Error ? e.message : 'Enregistrement impossible')
    } finally {
      inflight.current = false
    }
  }, [id])

  const update = useCallback((fn: (d: Doc) => void) => {
    if (!latest.current) return
    const next = structuredClone(latest.current)
    fn(next)
    latest.current = next
    setDoc(next)
    setState('saving')
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => { void flush() }, 300)
  }, [flush])

  return { doc, update, flush, reload: load, state, error, rev }
}

export function useView(id: string, rev: number, enabled: boolean) {
  return useQuery({
    queryKey: ['view', id, rev],
    queryFn: () => api<View>(`/projects/${id}/view`),
    enabled,
    placeholderData: keepPreviousData,
  })
}
