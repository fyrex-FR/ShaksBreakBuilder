const nf0 = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 })
const nf1 = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1, minimumFractionDigits: 1 })

export const eur0 = (n: number | null | undefined) => (n == null ? '—' : `${nf0.format(Math.round(n))} €`)
export const eur1 = (n: number | null | undefined) => (n == null ? '—' : `${nf1.format(n)} €`)
export const int = (n: number | null | undefined) => (n == null ? '—' : nf0.format(n))
export const ratio = (n: number) => `×${new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2, minimumFractionDigits: 2 }).format(n)}`

export function parseNum(s: string): number | null {
  const t = s.replace(/\s/g, '').replace(',', '.').replace('€', '')
  if (t === '') return null
  const n = Number(t)
  return Number.isFinite(n) && n >= 0 ? n : null
}

export const norm = (s: string) =>
  s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(' ')
}
