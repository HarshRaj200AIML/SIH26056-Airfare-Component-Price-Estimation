import {
  Bar,
  BarChart,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import type { FeatureContribution } from '../../lib/api/types'
import { formatINR, formatSignedINRPrecise } from '../../lib/format'

const INCREASE = '#b42318'
const DECREASE = '#0f7b57'

function axisFormatter(value: number): string {
  const abs = Math.abs(value)
  if (abs >= 1000) return `${value < 0 ? '−' : ''}₹${(abs / 1000).toFixed(abs >= 10000 ? 0 : 1)}k`
  return `₹${Math.round(value)}`
}

/**
 * Signed rupee contributions, plotted from the API's SHAP values exactly as returned.
 *
 * Red bars raise the estimate, green bars lower it; the length is the contribution in INR, so the
 * chart is readable without relying on colour alone (each bar is also labelled in the table below).
 */
export function ContributionChart({ contributions }: { contributions: FeatureContribution[] }) {
  const data = [...contributions]
    .sort((a, b) => Math.abs(b.contribution_inr) - Math.abs(a.contribution_inr))
    .map((item) => ({ ...item, name: item.label, value: item.contribution_inr }))

  const height = Math.max(240, data.length * 38)

  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 8, right: 20, bottom: 8, left: 8 }}
          barCategoryGap={6}
          role="img"
          aria-label="Feature contributions to the estimated fare, in rupees"
        >
          <XAxis
            type="number"
            tickFormatter={axisFormatter}
            tick={{ fontSize: 11, fill: '#5b6b82' }}
            axisLine={{ stroke: '#e3ecf6' }}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={132}
            tick={{ fontSize: 11, fill: '#334155' }}
            axisLine={false}
            tickLine={false}
          />
          <ReferenceLine x={0} stroke="#cfdced" />
          <Tooltip
            cursor={{ fill: 'rgba(11, 98, 214, 0.06)' }}
            content={({ active, payload }) => {
              if (!active || !payload || payload.length === 0) return null
              const item = payload[0]?.payload as FeatureContribution | undefined
              if (!item) return null
              return (
                <div className="rounded-xl border border-line bg-surface px-3 py-2 text-xs shadow-card">
                  <p className="font-semibold text-ink-900">{item.label}</p>
                  {item.input_value ? (
                    <p className="mt-0.5 text-ink-500">Value: {item.input_value}</p>
                  ) : (
                    <p className="mt-0.5 text-ink-500">Derived feature</p>
                  )}
                  <p className="tnum mt-1 font-medium text-ink-900">
                    {formatSignedINRPrecise(item.contribution_inr)}
                  </p>
                  <p className="tnum text-ink-500">
                    {formatINR(item.impact_share_pct)}% of total impact
                  </p>
                </div>
              )
            }}
          />
          <Bar dataKey="value" radius={[3, 3, 3, 3]} isAnimationActive={false}>
            {data.map((entry) => (
              <Cell
                key={entry.feature}
                fill={entry.contribution_inr >= 0 ? INCREASE : DECREASE}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
