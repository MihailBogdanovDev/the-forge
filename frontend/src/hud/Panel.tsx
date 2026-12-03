import type { CSSProperties, ReactNode } from 'react'

export function Brackets() {
  return (
    <span className="brackets" aria-hidden>
      <i />
      <i />
      <i />
      <i />
    </span>
  )
}

export function Panel({
  children,
  className = '',
  style,
}: {
  children: ReactNode
  className?: string
  style?: CSSProperties
}) {
  return (
    <section className={`panel brackets ${className}`} style={style}>
      <Brackets />
      {children}
    </section>
  )
}
