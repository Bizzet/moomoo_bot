import { NavLink } from 'react-router-dom'

const links = [
  { to: '/', label: 'Dashboard' },
  { to: '/pipeline', label: 'Pipeline' },
  { to: '/settings', label: 'Settings' },
  { to: '/levels', label: 'Levels' },
]

export default function Sidebar() {
  return (
    <nav className="w-56 bg-slate-900 border-r border-slate-700 p-4 flex flex-col gap-1">
      <h1 className="text-lg font-bold text-white mb-4 px-3">moomoo_bot</h1>
      {links.map((link) => (
        <NavLink
          key={link.to}
          to={link.to}
          end={link.to === '/'}
          className={({ isActive }) =>
            `block px-3 py-2 rounded text-sm transition-colors ${
              isActive
                ? 'bg-blue-600 text-white'
                : 'text-slate-400 hover:text-white hover:bg-slate-800'
            }`
          }
        >
          {link.label}
        </NavLink>
      ))}
    </nav>
  )
}
