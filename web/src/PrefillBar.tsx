import { useState } from 'react'
import { post } from './api'
import { useCtx } from './ctx'
import { Button, NumInput, Select } from './ui'

/** Bandeau « Pré-remplir les prix fixes »: même réglage (coefficient, arrondi, garder mes prix) pour les joueurs et pour les équipes. */
export default function PrefillBar({ scope, onClear }: { scope: 'joueurs' | 'equipes'; onClear?: () => void }) {
  const { id, flush, reload } = useCtx()
  const [coef, setCoef] = useState<number | null>(1)
  const [step, setStep] = useState('5')
  const [onlyMissing, setOnlyMissing] = useState(true)
  const [basis, setBasis] = useState('indicatif')
  const [busy, setBusy] = useState(false)

  const run = async () => {
    setBusy(true)
    try {
      await flush()
      await post(`/projects/${id}/prefill`, { coef: coef ?? 1, step: Number(step), only_missing: onlyMissing, scope, basis: scope === 'equipes' ? basis : 'indicatif' })
      await reload()
    } finally { setBusy(false) }
  }

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-fixed/30 bg-fixed-fill px-4 py-3 text-[13px]">
      <span className="font-bold text-fixed">Prix fixes {scope === 'joueurs' ? 'des spots joueur' : 'des spots équipe et groupes'}</span>
      {scope === 'equipes' && (
        <span className="flex items-center gap-1.5">à partir du <Select label="Base du prix" value={basis} className="w-60"
          options={[{ value: 'indicatif', label: 'prix repère (somme des joueurs)' }, { value: 'shaks', label: 'repère Shaks si équipe entière' }]} onChange={setBasis} /></span>
      )}
      <span className="flex items-center gap-1.5">× <NumInput label="Coefficient" value={coef} width="w-16" onCommit={setCoef} /></span>
      <span className="flex items-center gap-1.5">arrondi à <Select label="Arrondi" value={step} className="w-20" options={[{ value: '1', label: '1 €' }, { value: '5', label: '5 €' }, { value: '10', label: '10 €' }]} onChange={setStep} /></span>
      <label className="flex items-center gap-1.5"><input type="checkbox" checked={onlyMissing} onChange={e => setOnlyMissing(e.target.checked)} className="h-4 w-4 accent-[var(--color-fixed)]" /> garder mes prix déjà saisis</label>
      <Button variant="primary" onClick={() => { void run() }} disabled={busy}>{busy ? 'Calcul…' : 'Pré-remplir'}</Button>
      {onClear && <Button variant="quiet" onClick={onClear}>Effacer ces prix</Button>}
    </div>
  )
}
