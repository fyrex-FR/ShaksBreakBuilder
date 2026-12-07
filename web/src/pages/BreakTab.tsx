import { useMemo, useState } from 'react'
import AddBox from '../AddBox'
import { useCtx } from '../ctx'
import { cx, eur0, int } from '../lib'
import { Badge, Button, NumInput, Section, Select } from '../ui'

const TYPE_LABEL: Record<string, string> = {
  base: 'Base', insert: 'Insert', case_hit: 'Case hit', auto: 'Auto', memo: 'Memo', auto_memo: 'Auto-memo',
}

export default function BreakTab() {
  const { doc, update, catalog, view } = useCtx()
  const [setFilterRaw, setSetFilter] = useState('')
  const [showSets, setShowSets] = useState(false)
  const products = Object.entries(catalog.products)
  const inBreak = [...new Set(doc.lines.map(l => l.product))]
  const setFilter = inBreak.includes(setFilterRaw) ? setFilterRaw : (inBreak[0] ?? 'chromeblack')
  const labelOf = (_k: string, v: { label: string; year?: string }) => (v.year && !v.label.startsWith(v.year) ? `${v.label} (${v.year})` : v.label)

  const sets = useMemo(() => catalog.sets.filter(s => s.product === setFilter), [catalog.sets, setFilter])
  const total = doc.lines.reduce((a, l) => a + l.qty * l.unit_price, 0)

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,420px)]">
      <div className="grid gap-5">
        <Section title="Composition du break" hint="Les cartes d'un joueur sont comptées dans les sets que ces formats peuvent contenir (cotes Topps). Le prix des boxes sert à ramener les prix vendus ailleurs à la taille de ton break.">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-[13px]">
              <thead className="text-left text-xs text-ink-soft">
                <tr><th className="pb-2 font-normal">Produit</th><th className="pb-2 font-normal">Format</th><th className="pb-2 text-right font-normal">Qté</th><th className="pb-2 text-right font-normal">Prix de la box</th><th className="pb-2 text-right font-normal">Total</th><th /></tr>
              </thead>
              <tbody>
                {doc.lines.map((l, i) => {
                  const p = catalog.products[l.product]
                  return (
                    <tr key={i} className="border-t border-line align-top">
                      <td className="py-2 pr-2">
                        <Select label="Produit" value={l.product} className="w-64 max-w-full"
                          options={products.map(([k, v]) => ({ value: k, label: labelOf(k, v) }))}
                          onChange={v => update(d => { d.lines[i].product = v; d.lines[i].format = catalog.products[v].formats[0].key })} />
                        {l.product === 'stadium' && <p className="mt-1 max-w-[16rem] text-[11px] text-ink-soft">Cotes Topps (PDF du 30/09/2026): le Mega ne contient ni Club Super ni Members Only.</p>}
                        {l.product === 'chromeblack' && <p className="mt-1 max-w-[16rem] text-[11px] text-ink-soft">Cotes Chrome Black = autos seulement.</p>}
                      </td>
                      <td className="py-2 pr-2">
                        <Select label="Format" value={l.format} className="w-36"
                          options={p.formats.map(f => ({ value: f.key, label: f.label }))}
                          onChange={v => update(d => { d.lines[i].format = v })} />
                      </td>
                      <td className="py-2 text-right"><NumInput label="Quantité" value={l.qty} width="w-16" onCommit={n => update(d => { d.lines[i].qty = Math.round(n ?? 0) })} /></td>
                      <td className="py-2 text-right"><NumInput label="Prix de la box" value={l.unit_price} width="w-24" suffix="€" onCommit={n => update(d => { d.lines[i].unit_price = n ?? 0 })} /></td>
                      <td className="num py-2 pl-3 text-right font-bold">{eur0(l.qty * l.unit_price)}</td>
                      <td className="py-2 pl-2 text-right">
                        <button aria-label="Retirer cette ligne" onClick={() => update(d => { d.lines.splice(i, 1) })} className="h-8 w-8 rounded text-ink-soft hover:bg-danger-fill hover:text-danger">×</button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
              <tfoot>
                <tr className="border-t-2 border-ink">
                  <td colSpan={4} className="pt-2 text-right text-xs text-ink-soft">Valeur des boxes</td>
                  <td className="display num pt-1 pl-3 text-right text-2xl font-semibold">{eur0(total)}</td><td />
                </tr>
              </tfoot>
            </table>
          </div>
          <div className="mt-3">
            <AddBox catalog={catalog} onAdd={a => update(d => { d.lines.push({ product: a.product, format: a.format, qty: 1, unit_price: 0 }) })} />
            {doc.lines.some(l => l.qty > 0 && l.unit_price === 0) && <p className="mt-2 text-[13px] text-estimate">Renseigne le prix de la box (colonne « Prix de la box »): il sert à ramener les prix à la taille de ton break.</p>}
            {doc.lines.length === 0 && <p className="mt-2 text-[13px] text-ink-soft">Aucune box pour l'instant. Choisis un sport puis un produit ci-dessus.</p>}
          </div>
        </Section>

        <Section title="Prix des spots" hint="Choisis comment les spots partent sur Whatnot. Tu peux changer à tout moment: les prix saisis sont conservés.">
          <div className="grid gap-3 sm:grid-cols-2">
            {([
              { v: 'pdd', t: 'Départ à 1 €', d: 'Chaque spot part en enchère au même prix de départ. Le prix indicatif sert seulement de repère.' },
              { v: 'fixe', t: 'Prix fixe', d: 'Chaque spot a son prix, que tu fixes dans les onglets Joueurs et Équipes (avec un pré-remplissage possible).' },
            ] as const).map(o => (
              <label key={o.v} className={cx('cursor-pointer rounded-lg border-2 p-3', doc.mode === o.v ? (o.v === 'fixe' ? 'border-fixed bg-fixed-fill' : 'border-accent bg-accent-fill') : 'border-line hover:bg-tint')}>
                <input type="radio" name="mode" className="sr-only" checked={doc.mode === o.v} onChange={() => update(d => { d.mode = o.v })} />
                <span className="display block text-xl font-semibold">{o.t}</span>
                <span className="mt-0.5 block text-[13px] text-ink-soft">{o.d}</span>
              </label>
            ))}
          </div>
          {doc.mode === 'pdd' && (
            <p className="mt-3 flex items-center gap-2 text-[13px]">Prix de départ <NumInput label="Prix de départ" value={doc.start_price} width="w-20" suffix="€" onCommit={n => update(d => { d.start_price = n && n > 0 ? n : 1 })} /></p>
          )}
        </Section>

        <Section title="Qui a son propre spot ?" hint="Un joueur a son spot s'il vaut au moins ce prix indicatif. En dessous, il est regroupé dans le spot « reste de l'équipe ». Pour un PYT complet, un mix précis ou des groupes à toi, va dans l'onglet Équipes et groupes (ou force un joueur dans l'onglet Joueurs).">
          <p className="flex flex-wrap items-center gap-2 text-[13px]">
            Seuil <NumInput label="Seuil du spot joueur" value={doc.threshold} width="w-20" suffix="€" onCommit={n => update(d => { d.threshold = n ?? 12 })} />
            {view && <span className="text-ink-soft">→ {view.totals.spots_joueurs} spots joueur, {view.totals.spots_equipes} spots équipe</span>}
          </p>
        </Section>
      </div>

      <div className="grid content-start gap-5">
        {view && !view.has_sales ? (
          <Section title="Prix indicatifs" hint="Pas d'historique de ventes pour ces boxes.">
            <p className="text-[13px]">Les prix indicatifs sont <b>estimés d'après les cartes</b> de chaque joueur (modèle calé sur les ventes de PYP NBA). Il ne connaît pas la notoriété: une star sort <b>sous-estimée</b>. Corrige à la main dans les onglets Joueurs et Équipes (prix fixes ou catégories) ou garde le départ à 1 €.</p>
          </Section>
        ) : (
        <Section title="Prix vendus pris en compte" hint="Les prix des joueurs viennent de breaks passés, ramenés à la valeur de ton break. Décoche une source pour la sortir du calcul.">
          <p className="mb-3 flex flex-wrap items-center gap-2 text-[13px]" title="Un spot vendu à 1-3 € est parti au plancher, sans enchères: il le serait dans un break de n'importe quelle taille. Seule la part du prix au-dessus du seuil est multipliée.">
            Sans multiplicateur jusqu'à <NumInput label="Seuil sans multiplicateur" value={doc.no_mult_below} width="w-16" suffix="€" onCommit={n => update(d => { d.no_mult_below = n ?? 3 })} />
            <span className="text-ink-soft">0 = proportionnel à la taille du break</span>
          </p>
          <ul className="grid gap-2">
            {view?.sources.map(s => (
              <li key={s.id}>
                <label className="flex cursor-pointer items-start gap-2 rounded p-1.5 hover:bg-tint">
                  <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--color-accent)]" checked={s.included}
                    onChange={e => update(d => { const off = d.sources_off ?? []; d.sources_off = e.target.checked ? off.filter(x => x !== s.id) : [...new Set([...off, s.id])] })} />
                  <span className="min-w-0 flex-1">
                    <span className="flex flex-wrap items-center gap-1.5 font-bold">{s.name} <Badge tone={s.kind === 'pyp' ? 'accent' : 'neutral'}>{s.kind === 'pyp' ? 'PYP complet' : 'mixte'}</Badge></span>
                    <span className="block text-xs text-ink-soft">{s.composition} · valeur {eur0(s.base)} · {int(s.n)} ventes</span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-xs text-ink-soft">{(() => { const p = view?.sources.filter(s => s.kind === 'pyp').length ?? 0; const m = (view?.sources.length ?? 0) - p; return `Sources de la saison de ton break: ${p} PYP complets${m ? ` et ${m} breaks mixtes` : ''}.` })()} Le nombre de ventes de chaque joueur est affiché dans l'onglet Joueurs.</p>
        </Section>
        )}

        <Section title="Types de sets" hint="Avancé. Change le type d'un set si tu sais qu'il est mal classé: les compteurs de cartes se recalculent." right={<Button variant="quiet" onClick={() => setShowSets(s => !s)}>{showSets ? 'Masquer' : 'Afficher'}</Button>}>
          {showSets ? (
            <>
              <Select label="Produit" value={setFilter} className="mb-3 w-48" options={products.filter(([k]) => inBreak.includes(k)).map(([k, v]) => ({ value: k, label: labelOf(k, v) }))} onChange={setSetFilter} />
              <div className="max-h-[420px] overflow-auto">
                <table className="w-full text-[13px]">
                  <tbody>
                    {sets.map(s => {
                      const key = `${s.product}|${s.set}`
                      const cur = doc.set_types[key] ?? s.type
                      return (
                        <tr key={key} className="border-t border-line">
                          <td className="py-1.5 pr-2">
                            {s.set} <span className="num text-xs text-ink-soft">{s.cards}</span>
                            {s.note && <span className="block text-[11px] text-estimate">{s.note}</span>}
                          </td>
                          <td className="py-1.5 text-right">
                            <Select label={`Type de ${s.set}`} value={cur} className={cx('w-28', doc.set_types[key] && 'border-fixed bg-fixed-fill')}
                              options={catalog.types.map(t => ({ value: t, label: TYPE_LABEL[t] ?? t }))}
                              onChange={v => update(d => { if (v === s.type) delete d.set_types[key]; else d.set_types[key] = v })} />
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </>
          ) : <p className="text-[13px] text-ink-soft">{Object.keys(doc.set_types).length} type(s) modifié(s).</p>}
        </Section>
      </div>
    </div>
  )
}
