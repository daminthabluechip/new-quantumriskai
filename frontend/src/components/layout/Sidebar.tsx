import { NavLink } from 'react-router'
import { NAV_ITEMS } from '../../app/navigation'
import { CloseIcon } from '../icons'

interface SidebarProps {
  open: boolean
  onClose: () => void
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center gap-2.5 px-5">
        <div className="grid size-8 place-items-center rounded-lg bg-accent-600 text-sm font-bold text-white">QR</div>
        <div>
          <p className="text-sm font-semibold text-white">QuantumRisk AI</p>
          <p className="text-[11px] text-slate-400">Catastrophe risk analytics</p>
        </div>
      </div>
      <nav aria-label="Main navigation" className="flex-1 space-y-0.5 px-3 py-4">
        {NAV_ITEMS.map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === '/'}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive ? 'bg-navy-700 text-white' : 'text-slate-300 hover:bg-navy-800 hover:text-white'
              }`
            }
          >
            <Icon className="shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-navy-800 px-5 py-4 text-[11px] leading-relaxed text-slate-400">
        Development build · v0.1.0
        <br />
        Decision support only. Requires expert review.
      </div>
    </div>
  )
}

/** Fixed sidebar on large screens; slide-in drawer on small screens. */
export function Sidebar({ open, onClose }: SidebarProps) {
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 bg-navy-900 lg:block">
        <SidebarContent />
      </aside>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div className="absolute inset-0 bg-slate-900/50" onClick={onClose} aria-hidden="true" />
          <aside className="absolute inset-y-0 left-0 w-64 bg-navy-900 shadow-xl">
            <button
              type="button"
              onClick={onClose}
              className="absolute right-3 top-4 rounded-md p-1 text-slate-300 hover:bg-navy-800 hover:text-white"
              aria-label="Close navigation"
            >
              <CloseIcon />
            </button>
            <SidebarContent onNavigate={onClose} />
          </aside>
        </div>
      )}
    </>
  )
}
