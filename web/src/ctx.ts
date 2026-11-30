import { createContext, useContext } from 'react'
import type { Catalog, Doc, View } from './api'

export interface Ctx {
  id: string
  doc: Doc
  view: View | undefined
  catalog: Catalog
  update: (fn: (d: Doc) => void) => void
  flush: () => Promise<void>
  reload: () => Promise<void>
  rev: number
}

export const ProjectContext = createContext<Ctx | null>(null)

export function useCtx(): Ctx {
  const c = useContext(ProjectContext)
  if (!c) throw new Error('ProjectContext manquant')
  return c
}
