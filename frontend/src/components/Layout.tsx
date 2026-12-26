import clsx from 'clsx'
import { BrainCircuit, CircleDot, FolderClock, MapPinned, Scale, Truck } from 'lucide-react'
import { NavLink, Outlet, ScrollRestoration } from 'react-router-dom'

const NAV = [
  { to: '/junction', label: 'Roundabout', icon: CircleDot },
  { to: '/port', label: 'Felixstowe', icon: MapPinned },
  { to: '/truck', label: 'Truck', icon: Truck },
  { to: '/learning', label: 'Learning', icon: BrainCircuit },
  { to: '/scenarios', label: 'Scenarios', icon: FolderClock },
  { to: '/credibility', label: 'Credibility', icon: Scale },
]

export function Layout() {
  return (
    <div className="min-h-full flex flex-col">
      <a href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus() }} className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-white focus:p-2">Skip to content</a>
      <header className="bg-road text-white">
        <div className="mx-auto max-w-[1440px] px-5 pt-3 flex flex-wrap items-center gap-x-4 gap-y-1">
          <img src="./favicon.svg" alt="" className="h-9 w-9" />
          <div><div className="font-display font-semibold text-lg leading-none">RoundRig</div><div className="text-xs text-white/75 mt-1">Articulated trucks among human drivers at roundabouts</div></div>
        </div>
        <nav className="mx-auto max-w-[1440px] px-4 pt-2 flex gap-1 overflow-x-auto" aria-label="Main">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={({ isActive }) => clsx('flex items-center gap-1.5 rounded-t-md px-3 py-2 text-sm whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-truck focus-visible:-outline-offset-2',
              isActive ? 'bg-floor text-ink font-medium' : 'text-white/85 hover:bg-white/10')}><Icon size={15} aria-hidden /> {label}</NavLink>
          ))}
        </nav>
      </header>
      <main id="main" tabIndex={-1} className="flex-1 mx-auto w-full max-w-[1440px] px-5 py-6 outline-none"><Outlet /></main>
      <footer className="border-t border-line text-xs text-ink-soft">
        <div className="mx-auto max-w-[1440px] px-5 py-3 flex flex-wrap gap-x-4 gap-y-1">
          <span>RoundRig 0.1.0 by Waqas Ahmad. A self-initiated research demo, not affiliated with ORI.AI, the University of Glasgow or the Port of Felixstowe. Not for controlling real vehicles.</span>
          <span>Map © OpenStreetMap contributors. Traffic counts: Department for Transport, OGL v3.0.</span>
          <a className="underline" href="https://github.com/malikwaqas077/roundrig">Source on GitHub</a>
          <a className="underline" href="api/docs">API docs</a>
        </div>
      </footer>
      <ScrollRestoration />
    </div>
  )
}
