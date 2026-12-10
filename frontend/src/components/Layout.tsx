import { NavLink } from "react-router-dom"
import { Briefcase, User, FileText, LayoutDashboard } from "lucide-react"
import type { ReactNode } from "react"

interface LayoutProps {
  children: ReactNode
}

const NAV = [
  { to: "/", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/jobs", icon: Briefcase, label: "Jobs" },
  { to: "/applications", icon: FileText, label: "Applications" },
  { to: "/profile", icon: User, label: "Profile" },
]

export function Layout({ children }: LayoutProps) {
  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <aside className="w-56 bg-uvic-blue text-white flex flex-col shrink-0">
        <div className="px-6 py-5 border-b border-blue-700">
          <h1 className="font-bold text-lg leading-tight">UVic Co-op Bot</h1>
          <p className="text-blue-200 text-xs mt-0.5">Auto-Apply Assistant</p>
        </div>
        <nav className="flex-1 py-4">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-6 py-3 text-sm transition-colors ${
                  isActive
                    ? "bg-blue-800 text-white font-medium"
                    : "text-blue-200 hover:bg-blue-700 hover:text-white"
                }`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="px-6 py-4 text-xs text-blue-300 border-t border-blue-700">
          Runs locally · Data stays on your Mac
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto bg-gray-50">
        <div className="max-w-5xl mx-auto px-6 py-8">{children}</div>
      </main>
    </div>
  )
}
