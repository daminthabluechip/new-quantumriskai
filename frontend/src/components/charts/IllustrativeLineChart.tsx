import { useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Button } from '../ui/Button'
import { MockDataBanner } from '../ui/MockDataBanner'

/**
 * Line chart for ILLUSTRATIVE data only. Always renders the MOCK banner.
 * Colours: dataviz reference palette slots 1 (blue) and 2 (orange). Slot 2 is
 * below 3:1 contrast on white, so a legend and a table view are provided.
 */

export interface SeriesSpec<K extends string> {
  key: K
  label: string
}

interface IllustrativeLineChartProps<K extends string> {
  data: Array<Record<K | 'x', number>>
  series: SeriesSpec<K>[]
  xLabel: string
  yLabel: string
  logX?: boolean
  step?: boolean
  height?: number
}

const SERIES_COLORS = ['var(--color-chart-series-1)', 'var(--color-chart-series-2)']
const AXIS_TICK = { fill: 'var(--color-chart-ink-secondary)', fontSize: 12 }

export function IllustrativeLineChart<K extends string>({
  data,
  series,
  xLabel,
  yLabel,
  logX = false,
  step = false,
  height = 260,
}: IllustrativeLineChartProps<K>) {
  const [showTable, setShowTable] = useState(false)

  return (
    <div>
      <MockDataBanner />
      <div className="mb-2 flex justify-end">
        <Button variant="ghost" onClick={() => setShowTable((v) => !v)} aria-pressed={showTable}>
          {showTable ? 'Show chart' : 'Show table'}
        </Button>
      </div>
      {showTable ? (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Illustrative placeholder data</caption>
            <thead className="text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-4 font-medium">{xLabel}</th>
                {series.map((s) => (
                  <th key={s.key} className="py-2 pr-4 font-medium">
                    {s.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="tabular divide-y divide-slate-100">
              {data.map((row) => (
                <tr key={row.x}>
                  <td className="py-1.5 pr-4">{row.x.toLocaleString()}</td>
                  {series.map((s) => (
                    <td key={s.key} className="py-1.5 pr-4">
                      {row[s.key]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div style={{ height }} role="img" aria-label={`Illustrative chart of ${yLabel} against ${xLabel}`}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 8, right: 16, bottom: 24, left: 8 }}>
              <CartesianGrid stroke="var(--color-chart-grid)" vertical={false} />
              <XAxis
                dataKey="x"
                type="number"
                scale={logX ? 'log' : 'linear'}
                domain={['dataMin', 'dataMax']}
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={{ stroke: 'var(--color-chart-axis)' }}
                tickFormatter={(v: number) => v.toLocaleString()}
                label={{ value: xLabel, position: 'insideBottom', offset: -14, ...AXIS_TICK }}
              />
              <YAxis
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                width={48}
                label={{ value: yLabel, angle: -90, position: 'insideLeft', ...AXIS_TICK }}
              />
              <Tooltip
                contentStyle={{ borderRadius: 8, borderColor: '#e2e8f0', fontSize: 12 }}
                labelFormatter={(v) => `${xLabel}: ${Number(v).toLocaleString()} (illustrative)`}
              />
              {/* A single series needs no legend; the card title names it. */}
              {series.length > 1 && (
                <Legend verticalAlign="top" height={28} iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
              )}
              {series.map((s, i) => (
                <Line
                  key={s.key}
                  type={step ? 'stepAfter' : 'monotone'}
                  dataKey={s.key}
                  name={s.label}
                  stroke={SERIES_COLORS[i % SERIES_COLORS.length]}
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 4 }}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
