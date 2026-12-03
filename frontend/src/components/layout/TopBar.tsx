import { useLocation } from 'react-router'
import { NAV_ITEMS } from '../../app/navigation'
import { MenuIcon } from '../icons'
import { StatusBadge } from '../ui/StatusBadge'
import { BackendStatusPill } from './BackendStatusPill'

export function TopBar({ onOpenMenu }: { onOpenMenu: () => void }) {
  const { pathname } = useLocation()
  const current = NAV_ITEMS.find((item) => (item.path === '/' ? pathname === '/' : pathname.startsWith(item.path)))

  return (
    <header className="sticky top-0 z-20 flex h-16 print:hidden items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
      <button
        type="button"
        onClick={onOpenMenu}
        className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
        aria-label="Open navigation"
      >
        <MenuIcon />
      </button>
      <nav aria-label="Breadcrumb" className="min-w-0 flex-1 truncate text-sm">
        <span className="text-slate-500">QuantumRisk AI</span>
        <span className="mx-2 text-slate-300">/</span>
        <span className="font-medium text-slate-900">{current?.label ?? 'Not found'}</span>
      </nav>
      <div className="flex items-center gap-2">
        <span className="hidden sm:inline">
          <StatusBadge tone="info">Sample data</StatusBadge>
        </span>
        <BackendStatusPill />
      </div>
    </header>
  )
}
