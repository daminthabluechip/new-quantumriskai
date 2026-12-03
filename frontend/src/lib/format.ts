/** Display formatting only. No risk computation belongs in the frontend. */

export function formatUsdMillions(amount: number): string {
  return `USD ${(amount / 1_000_000).toLocaleString('en-US', { maximumFractionDigits: 1 })} million`
}

export function formatDateTime(value: Date | string): string {
  const date = typeof value === 'string' ? new Date(value) : value
  return date.toLocaleString('en-GB', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${Math.floor(seconds)} s`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes} min`
  const hours = Math.floor(minutes / 60)
  return `${hours} h ${minutes % 60} min`
}

export function humanize(value: string): string {
  const text = value.replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/** A probability written as a percentage, for display only: 0.01 becomes "1%". */
export function formatPercent(probability: number): string {
  const percent = probability * 100
  if (percent === 0) return '0%'
  return `${percent.toLocaleString('en-US', { maximumSignificantDigits: 3, maximumFractionDigits: 12 })}%`
}

/** An amount in whole counts of the test unit, for display only. */
export function formatUnits(amount: number): string {
  const text = amount.toLocaleString('en-US', { maximumSignificantDigits: 4, maximumFractionDigits: 12 })
  return `${text} ${amount === 1 ? 'unit' : 'units'}`
}

/** A value from the engine written for people: a probability as a percentage, an amount in units. */
export function formatQuantity(quantity: 'probability' | 'money_counts', value: number): string {
  return quantity === 'probability' ? formatPercent(value) : formatUnits(value)
}

export function formatCount(value: number): string {
  return value.toLocaleString('en-US')
}

export function formatSeconds(seconds: number): string {
  return seconds < 10 ? `${seconds.toLocaleString('en-US', { maximumSignificantDigits: 2 })} s` : `${Math.round(seconds)} s`
}

export function formatMegabytes(bytes: number): string {
  return `${(bytes / 1_048_576).toLocaleString('en-US', { maximumFractionDigits: 0 })} MB`
}
