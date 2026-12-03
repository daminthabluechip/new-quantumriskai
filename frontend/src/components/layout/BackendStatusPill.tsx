import { useBackendStatus, type ConnectionState } from '../../context/BackendStatusContext'
import { StatusBadge, type Tone } from '../ui/StatusBadge'

export const CONNECTION_DISPLAY: Record<ConnectionState, { tone: Tone; label: string }> = {
  checking: { tone: 'neutral', label: 'Connecting…' },
  connected: { tone: 'good', label: 'Connected' },
  degraded: { tone: 'warning', label: 'Limited' },
  unreachable: { tone: 'critical', label: 'Not connected' },
}

export function BackendStatusPill() {
  const { state } = useBackendStatus()
  const { tone, label } = CONNECTION_DISPLAY[state]
  return (
    <span data-testid="backend-status-pill">
      <StatusBadge tone={tone}>{label}</StatusBadge>
    </span>
  )
}
