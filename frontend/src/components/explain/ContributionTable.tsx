import type { FeatureContribution } from '../../lib/api/types'
import { formatPercent, formatSignedINRPrecise } from '../../lib/format'
import { cn } from '../../lib/cn'

/** The accessible, numeric counterpart to the chart — same values, no colour dependency. */
export function ContributionTable({ contributions }: { contributions: FeatureContribution[] }) {
  const sorted = [...contributions].sort(
    (a, b) => Math.abs(b.contribution_inr) - Math.abs(a.contribution_inr),
  )

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] border-collapse text-sm">
        <caption className="sr-only">
          Feature contributions to the estimate, in Indian rupees, from the explanation endpoint
        </caption>
        <thead>
          <tr className="border-b border-line">
            <th scope="col" className="table-head">Feature</th>
            <th scope="col" className="table-head">Input value</th>
            <th scope="col" className="table-head text-right">Contribution</th>
            <th scope="col" className="table-head text-right">Share</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((item) => (
            <tr key={item.feature} className="border-b border-line/70 last:border-0">
              <th scope="row" className="table-cell text-left font-medium text-ink-900">
                {item.label}
              </th>
              <td className="table-cell">
                {item.input_value ?? <span className="text-ink-400">derived</span>}
              </td>
              <td
                className={cn(
                  'table-cell tnum text-right font-semibold',
                  item.contribution_inr >= 0 ? 'text-danger-600' : 'text-success-600',
                )}
              >
                {formatSignedINRPrecise(item.contribution_inr)}
                <span className="ml-1 text-[11px] font-normal text-ink-400">
                  {item.contribution_inr >= 0 ? 'raises' : 'lowers'}
                </span>
              </td>
              <td className="table-cell tnum text-right text-ink-500">
                {formatPercent(item.impact_share_pct, 2)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
