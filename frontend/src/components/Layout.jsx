import React, { useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Building2,
  BookOpen,
  Users,
  GitBranch,
  DoorOpen,
  FlaskConical,
  Layers,
  Clock,
  Sparkles,
  Sliders,
  Cpu,
  CalendarDays,
  AlertOctagon,
  BarChart3,
  Settings,
  LogOut,
  Menu,
  X,
  GraduationCap,
  ChevronRight,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const navGroups = [
  {
    title: 'Overview',
    items: [
      { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
      { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    ],
  },
  {
    title: 'Academic & Resources',
    items: [
      { to: '/academic-structure', label: 'Academic Structure', icon: Building2 },
      { to: '/subjects', label: 'Subjects', icon: BookOpen },
      { to: '/teachers', label: 'Teachers', icon: Users },
      { to: '/allocations', label: 'Subject Allocations', icon: GitBranch },
      { to: '/classrooms', label: 'Classrooms', icon: DoorOpen },
      { to: '/laboratories', label: 'Laboratories', icon: FlaskConical },
      { to: '/batches', label: 'Practical Batches', icon: Layers },
      { to: '/shifts', label: 'Shifts', icon: Clock },
      { to: '/electives', label: 'Electives', icon: Sparkles },
    ],
  },
  {
    title: 'Timetable Engine',
    items: [
      { to: '/configuration', label: 'Timetable Configuration', icon: Sliders },
      { to: '/generate', label: 'Generate Timetable', icon: Cpu },
      { to: '/viewer', label: 'Timetable Viewer', icon: CalendarDays },
      { to: '/conflicts', label: 'Conflict Reports', icon: AlertOctagon },
    ],
  },
  {
    title: 'System',
    items: [{ to: '/settings', label: 'Settings', icon: Settings }],
  },
];

const allItems = navGroups.flatMap((g) => g.items);

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  const currentNav =
    allItems.find((i) => (i.end ? location.pathname === i.to : location.pathname.startsWith(i.to) && i.to !== '/')) ||
    allItems[0];

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/60 backdrop-blur-xs lg:hidden animate-fadeIn"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-68 bg-gradient-to-b from-slate-950 via-slate-900 to-navy-900 text-slate-200 flex flex-col border-r border-slate-800/80 shadow-2xl transition-transform duration-300 ease-out lg:static lg:translate-x-0 lg:w-64 shrink-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800/90">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 text-white shadow-lg shadow-blue-600/30">
              <GraduationCap className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-white tracking-tight leading-tight">EduSchedule Pro</div>
              <div className="text-[11px] text-slate-400">College Timetable Suite</div>
            </div>
          </div>
          <button
            className="lg:hidden p-1 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
          {navGroups.map((group) => (
            <div key={group.title}>
              <div className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {group.title}
              </div>
              <div className="space-y-0.5">
                {group.items.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `group flex items-center gap-3 px-3 py-2 rounded-xl text-[13px] font-medium transition-all duration-150 ${
                        isActive
                          ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-md shadow-blue-600/25'
                          : 'text-slate-300 hover:bg-slate-800/70 hover:text-white hover:translate-x-0.5'
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 shrink-0 transition-transform group-hover:scale-110" />
                    <span className="truncate flex-1">{label}</span>
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800/90 bg-slate-950/40">
          <div className="flex items-center gap-2.5 mb-3">
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-blue-500 to-indigo-500 flex items-center justify-center text-xs font-bold text-white shrink-0">
              {(user?.full_name || user?.email || 'A').charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="text-xs font-semibold text-white truncate">{user?.full_name || 'Administrator'}</div>
              <div className="text-[11px] text-slate-400 truncate">{user?.email}</div>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-slate-800/90 hover:bg-slate-700 text-slate-200 text-xs font-medium transition"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white/85 backdrop-blur-md border-b border-slate-200/80 px-4 sm:px-6 py-3 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="lg:hidden p-2 rounded-xl text-slate-600 hover:bg-slate-100 transition"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2 text-xs sm:text-sm min-w-0">
              <span className="hidden sm:inline text-slate-400 font-medium">AI &amp; DS Department</span>
              <ChevronRight className="hidden sm:inline w-3.5 h-3.5 text-slate-300" />
              <span className="font-semibold text-slate-800 truncate">{currentNav?.label}</span>
            </div>
          </div>
          <div className="flex items-center gap-2.5 shrink-0">
            <NavLink
              to="/viewer"
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200/80 text-slate-700 text-xs font-medium transition"
            >
              <CalendarDays className="w-3.5 h-3.5 text-blue-600" />
              College Timetable
            </NavLink>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-blue-50 text-blue-700 border border-blue-200/80">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              CP-SAT Ready
            </span>
          </div>
        </header>

        <main key={location.pathname} className="flex-1 p-4 sm:p-6 overflow-x-hidden animate-fadeInUp">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
