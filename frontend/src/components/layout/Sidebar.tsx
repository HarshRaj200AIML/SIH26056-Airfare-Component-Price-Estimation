import {
  Activity,
  BellRing,
  BrainCircuit,
  CalendarDays,
  ChartColumn,
  Database,
  FileSpreadsheet,
  FlaskConical,
  Gauge,
  History,
  LayoutDashboard,
  Leaf,
  Lightbulb,
  PlaneTakeoff,
  Route,
  ShieldAlert,
  Sparkles,
  Telescope,
  TrendingUp,
  X,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'

import { cn } from '../../lib/cn'

export const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/predict', label: 'Predict fare', icon: Sparkles },
  { to: '/results', label: 'Results', icon: ChartColumn },
  { to: '/batch', label: 'Batch prediction', icon: FileSpreadsheet },
  { to: '/data-intelligence', label: 'Data intelligence', icon: Database },
  { to: '/advice', label: 'Buy or wait', icon: Lightbulb },
  { to: '/fare-calendar', label: 'Fare calendar', icon: CalendarDays },
  { to: '/explain', label: 'Explainable AI', icon: BrainCircuit },
  { to: '/history', label: 'History', icon: History },
  { to: '/model', label: 'About the model', icon: PlaneTakeoff, end: true },
  { to: '/model-evaluation', label: 'Model evaluation', icon: Telescope },
  { to: '/model-research', label: 'Model research', icon: FlaskConical },
  { to: '/route-reliability', label: 'Route reliability', icon: Gauge },
  { to: '/temporal-intelligence', label: 'Temporal intelligence', icon: TrendingUp },
  { to: '/route-optimizer', label: 'Route optimizer', icon: Route },
  { to: '/anomalies', label: 'Anomaly intelligence', icon: ShieldAlert },
  { to: '/alerts', label: 'Smart alerts', icon: BellRing },
  { to: '/eco', label: 'Eco intelligence', icon: Leaf },
  { to: '/status', label: 'API status', icon: Activity },
] as const

function Brand() {
  return (
    <div className="flex items-center gap-3 px-1">
      <span className="grid size-10 place-items-center rounded-xl bg-brand-600 text-white shadow-sm">
        <PlaneTakeoff className="size-5" aria-hidden="true" />
      </span>
      <div className="leading-tight">
        <p className="text-[15px] font-semibold tracking-[-0.01em] text-ink-900">Airfare Intelligence</p>
        <p className="text-[11px] font-medium tracking-wide text-ink-500 uppercase">
          SIH 2026 · SIH26056
        </p>
      </div>
    </div>
  )
}

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Main navigation" className="mt-7">
      <ul className="space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={'end' in item ? item.end : false}
                onClick={onNavigate}
                className={({ isActive }) => cn('nav-link', isActive && 'nav-link-active')}
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={cn('size-[18px]', isActive ? 'text-brand-600' : 'text-ink-400')}
                      aria-hidden="true"
                    />
                    <span>{item.label}</span>
                  </>
                )}
              </NavLink>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

function SidebarFooter() {
  return (
    <div className="mt-auto space-y-3 px-1 pt-8">
      <div className="rounded-xl border border-line bg-canvas p-3">
        <p className="text-[11px] font-semibold tracking-wider text-ink-500 uppercase">
          Model estimate
        </p>
        <p className="mt-1 text-[12px] leading-relaxed text-ink-500">
          Estimates come from historical dataset patterns. They are not live airline quotations.
        </p>
      </div>
      <p className="text-[11px] text-ink-400">Frontend v1.0 · API v1</p>
    </div>
  )
}

/** Desktop sidebar (≥1024 px). */
export function Sidebar() {
  return (
    <aside className="sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-line bg-surface px-4 py-6 lg:flex">
      <Brand />
      <NavList />
      <SidebarFooter />
    </aside>
  )
}

/** Mobile drawer; the trigger lives in the top bar. */
export function SidebarDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 lg:hidden">
      <button
        type="button"
        className="absolute inset-0 bg-ink-900/30 backdrop-blur-[1px]"
        aria-label="Close navigation"
        onClick={onClose}
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Navigation"
        className="relative flex h-full w-[286px] max-w-[85vw] flex-col overflow-y-auto border-r border-line bg-surface px-4 py-5 shadow-xl"
      >
        <div className="flex items-start justify-between gap-2">
          <Brand />
          <button type="button" onClick={onClose} className="btn-ghost -mt-1 p-2" aria-label="Close navigation">
            <X className="size-5" aria-hidden="true" />
          </button>
        </div>
        <NavList onNavigate={onClose} />
        <SidebarFooter />
      </div>
    </div>
  )
}
