import { useEffect, useRef, useState, type ReactNode } from 'react'
import { cx, parseNum } from './lib'

/** Champ numérique: la saisie reste libre, la valeur est validée à la sortie du champ ou sur Entrée. */
export function NumInput({ value, onCommit, placeholder, className, width = 'w-20', label, suffix, suffixClass, disabled, tone }: {
  value: number | null | undefined
  onCommit: (n: number | null) => void
  placeholder?: string
  className?: string
  width?: string
  label: string
  suffix?: string
  suffixClass?: string
  disabled?: boolean
  tone?: 'fixed'
}) {
  const show = (v: number | null | undefined) => (v == null ? '' : String(v).replace('.', ','))
  const [text, setText] = useState(show(value))
  const focused = useRef(false)
  useEffect(() => { if (!focused.current) setText(show(value)) }, [value])

  const commit = () => {
    const n = parseNum(text)
    if (text.trim() !== '' && n == null) { setText(show(value)); return }
    if (n !== (value ?? null)) onCommit(n)
    setText(show(n))
  }
  return (
    <span className={cx('inline-flex items-center', className)}>
      <input
        type="text" inputMode="decimal" aria-label={label} placeholder={placeholder} disabled={disabled}
        value={text}
        onFocus={e => { focused.current = true; e.currentTarget.select() }}
        onBlur={() => { focused.current = false; commit() }}
        onChange={e => setText(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur() }}
        className={cx(
          'num h-8 rounded border px-2 text-right text-[13px] placeholder:text-ink-soft/60 disabled:opacity-40',
          tone === 'fixed' ? 'border-fixed/40 bg-fixed-fill text-fixed font-bold' : 'border-line bg-surface',
          width,
        )}
      />
      {suffix && <span className={cx('ml-1 text-ink-soft text-xs', suffixClass)}>{suffix}</span>}
    </span>
  )
}

export function Select<T extends string>({ value, onChange, options, label, className, disabled }: {
  value: T
  onChange: (v: T) => void
  options: { value: T; label: string; disabled?: boolean }[]
  label: string
  className?: string
  disabled?: boolean
}) {
  return (
    <select
      aria-label={label} value={value} disabled={disabled}
      onChange={e => onChange(e.target.value as T)}
      className={cx('h-8 rounded border border-line bg-surface px-1.5 text-[13px] disabled:opacity-50', className)}
    >
      {options.map(o => <option key={o.value} value={o.value} disabled={o.disabled}>{o.label}</option>)}
    </select>
  )
}

export function Badge({ children, tone = 'neutral', title }: { children: ReactNode; tone?: 'neutral' | 'accent' | 'fixed' | 'estimate' | 'ok' | 'danger'; title?: string }) {
  const t = {
    neutral: 'bg-tint text-ink-soft',
    accent: 'bg-accent-fill text-accent-strong',
    fixed: 'bg-fixed-fill text-fixed',
    estimate: 'bg-estimate-fill text-estimate',
    ok: 'bg-ok-fill text-ok',
    danger: 'bg-danger-fill text-danger',
  }[tone]
  return <span title={title} className={cx('inline-block rounded px-1.5 py-0.5 text-[11px] font-bold leading-4 whitespace-nowrap', t)}>{children}</span>
}

export function Button({ children, onClick, variant = 'secondary', disabled, type = 'button', className }: {
  children: ReactNode; onClick?: () => void; variant?: 'primary' | 'secondary' | 'quiet' | 'danger'; disabled?: boolean; type?: 'button' | 'submit'; className?: string
}) {
  const v = {
    primary: 'bg-accent text-on-accent hover:bg-accent-strong border-transparent',
    secondary: 'bg-surface border-line hover:bg-tint',
    quiet: 'bg-transparent border-transparent text-accent-strong hover:bg-accent-fill',
    danger: 'bg-surface border-danger/40 text-danger hover:bg-danger-fill',
  }[variant]
  return (
    <button type={type} onClick={onClick} disabled={disabled}
      className={cx('h-9 rounded border px-3 text-[13px] font-bold disabled:cursor-not-allowed disabled:opacity-40', v, className)}>
      {children}
    </button>
  )
}

export function Section({ title, hint, children, right }: { title: string; hint?: ReactNode; children: ReactNode; right?: ReactNode }) {
  return (
    <section className="rounded-lg border border-line bg-surface">
      <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line px-4 py-3">
        <div>
          <h2 className="display text-xl font-semibold leading-6">{title}</h2>
          {hint && <p className="mt-0.5 max-w-prose text-[13px] text-ink-soft">{hint}</p>}
        </div>
        {right}
      </header>
      <div className="p-4">{children}</div>
    </section>
  )
}

export const DEBUT_HINT = "Sa seule carte dans ce break est une NBA Debut Patch (Chrome Update): carte spéciale, il n'a rien d'autre à offrir."
