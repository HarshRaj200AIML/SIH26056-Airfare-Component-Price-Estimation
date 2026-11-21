import { AlertTriangle, CheckCircle2, Info, XCircle } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '../../lib/cn'

export type AlertTone = 'info' | 'success' | 'warn' | 'danger'

const styles: Record<AlertTone, { wrapper: string; icon: ReactNode }> = {
  info: {
    wrapper: 'border-brand-200 bg-brand-50 text-brand-900',
    icon: <Info className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden="true" />,
  },
  success: {
    wrapper: 'border-success-600/20 bg-success-50 text-ink-900',
    icon: <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success-600" aria-hidden="true" />,
  },
  warn: {
    wrapper: 'border-warn-600/20 bg-warn-50 text-ink-900',
    icon: <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warn-600" aria-hidden="true" />,
  },
  danger: {
    wrapper: 'border-danger-600/20 bg-danger-50 text-ink-900',
    icon: <XCircle className="mt-0.5 size-4 shrink-0 text-danger-600" aria-hidden="true" />,
  },
}

interface AlertProps {
  tone?: AlertTone
  title?: string
  children?: ReactNode
  action?: ReactNode
  className?: string
  /** Announce changes to assistive tech (used for async results). */
  live?: boolean
}

export function Alert({
  tone = 'info',
  title,
  children,
  action,
  className,
  live = false,
}: AlertProps) {
  const style = styles[tone]
  return (
    <div
      role={tone === 'danger' ? 'alert' : 'status'}
      aria-live={live ? (tone === 'danger' ? 'assertive' : 'polite') : undefined}
      className={cn('flex gap-3 rounded-xl border px-4 py-3.5 text-sm', style.wrapper, className)}
    >
      {style.icon}
      <div className="min-w-0 flex-1">
        {title ? <p className="font-semibold">{title}</p> : null}
        {/* Errors quote paths and request ids with no spaces; without wrapping one long token
            stretches the whole page horizontally on a phone. */}
        {children ? (
          <div
            className={cn(
              'text-[13px] leading-relaxed [overflow-wrap:anywhere]',
              title && 'mt-1 opacity-90',
            )}
          >
            {children}
          </div>
        ) : null}
      </div>
      {action ? <div className="shrink-0 self-center">{action}</div> : null}
    </div>
  )
}
