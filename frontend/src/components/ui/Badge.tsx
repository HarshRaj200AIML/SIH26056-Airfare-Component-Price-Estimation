import type { ReactNode } from 'react'

import { cn } from '../../lib/cn'

export type BadgeTone = 'neutral' | 'brand' | 'success' | 'warn' | 'danger'

const tones: Record<BadgeTone, string> = {
  neutral: 'bg-canvas text-ink-500 ring-1 ring-line',
  brand: 'bg-brand-50 text-brand-700 ring-1 ring-brand-200',
  success: 'bg-success-50 text-success-600 ring-1 ring-success-600/20',
  warn: 'bg-warn-50 text-warn-600 ring-1 ring-warn-600/20',
  danger: 'bg-danger-50 text-danger-600 ring-1 ring-danger-600/20',
}

interface BadgeProps {
  tone?: BadgeTone
  children: ReactNode
  icon?: ReactNode
  className?: string
}

export function Badge({ tone = 'neutral', children, icon, className }: BadgeProps) {
  return (
    <span className={cn('badge', tones[tone], className)}>
      {icon}
      {children}
    </span>
  )
}

interface DotProps {
  tone: 'success' | 'warn' | 'danger' | 'neutral'
}

const dotTones: Record<DotProps['tone'], string> = {
  success: 'bg-success-600',
  warn: 'bg-warn-600',
  danger: 'bg-danger-600',
  neutral: 'bg-ink-400',
}

export function StatusDot({ tone }: DotProps) {
  return (
    <span className="relative flex size-2" aria-hidden="true">
      <span className={cn('size-2 rounded-full', dotTones[tone])} />
    </span>
  )
}
