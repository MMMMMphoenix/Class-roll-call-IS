import React, { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  BarChart3,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Database,
  FileCheck2,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  QrCode,
  ShieldCheck,
  Smartphone,
  X,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { cn } from '@/lib/utils'

interface NavItem {
  to: string
  label: string
  icon: React.ComponentType<{ className?: string }>
  roles: Array<'admin' | 'teacher' | 'student'>
}

const NAV_ITEMS: NavItem[] = [
  { to: '/', label: '总览工作台', icon: LayoutDashboard, roles: ['admin', 'teacher', 'student'] },
  { to: '/timetable', label: '周课表视图', icon: CalendarDays, roles: ['admin', 'teacher', 'student'] },
  { to: '/attendance', label: '课堂点名与大屏', icon: QrCode, roles: ['admin', 'teacher'] },
  { to: '/m/checkin', label: '手机扫码签到', icon: Smartphone, roles: ['student'] },
  { to: '/appeals', label: '请假与补签审批', icon: FileCheck2, roles: ['admin', 'teacher', 'student'] },
  { to: '/analytics', label: '考勤统计与报表', icon: BarChart3, roles: ['admin', 'teacher'] },
  { to: '/academics', label: '教务与教学班', icon: BookOpen, roles: ['admin', 'teacher'] },
  { to: '/data-center', label: '无门槛数据中心', icon: Database, roles: ['admin', 'teacher'] },
]

const ROLE_LABELS = {
  admin: { name: '教务管理员', color: 'bg-indigo-100 text-indigo-700' },
  teacher: { name: '任课教师', color: 'bg-blue-100 text-blue-700' },
  student: { name: '在校学生', color: 'bg-emerald-100 text-emerald-700' },
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  if (!user) return <>{children}</>

  const visibleNav = NAV_ITEMS.filter((item) => item.roles.includes(user.role))
  const roleInfo = ROLE_LABELS[user.role]

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Sidebar Desktop */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col bg-slate-900 text-slate-100 shrink-0">
        <div className="flex items-center gap-3 px-6 py-5 border-b border-slate-800">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 shadow-lg shadow-blue-600/30">
            <GraduationCap className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="font-bold text-sm tracking-tight text-white">智慧课堂考勤系统</div>
            <div className="text-[11px] text-slate-400">Smart Attendance v2.0</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
          {visibleNav.map((item) => {
            const Icon = item.icon
            const active =
              item.to === '/'
                ? location.pathname === '/'
                : location.pathname.startsWith(item.to)
            return (
              <Link
                key={item.to}
                to={item.to}
                className={cn(
                  'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all',
                  active
                    ? 'bg-blue-600 text-white shadow-md shadow-blue-600/25'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            )
          })}
        </nav>

        <div className="border-t border-slate-800 p-4">
          <div className="rounded-xl bg-slate-800/80 p-3 mb-3">
            <div className="flex items-center justify-between gap-2">
              <div className="truncate font-semibold text-sm text-white">{user.display_name}</div>
              <span className={cn('rounded-full px-2 py-0.5 text-[10px] font-semibold', roleInfo.color)}>
                {roleInfo.name}
              </span>
            </div>
            <div className="mt-1 text-xs text-slate-400 truncate">
              账号：{user.username}
              {user.student ? ` · ${user.student.admin_class_name}` : ''}
              {user.teacher ? ` · ${user.teacher.title || '教师'}` : ''}
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800 hover:text-white transition-colors"
          >
            <LogOut className="h-3.5 w-3.5" />
            退出登录
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 flex w-64 flex-col bg-slate-900 text-white">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
              <span className="font-bold text-sm">智慧课堂考勤系统</span>
              <button onClick={() => setMobileOpen(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <nav className="flex-1 p-3 space-y-1">
              {visibleNav.map((item) => {
                const Icon = item.icon
                const active = item.to === '/' ? location.pathname === '/' : location.pathname.startsWith(item.to)
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileOpen(false)}
                    className={cn(
                      'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium',
                      active ? 'bg-blue-600 text-white' : 'text-slate-300 hover:bg-slate-800'
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.label}</span>
                  </Link>
                )
              })}
            </nav>
            <div className="p-4 border-t border-slate-800">
              <button
                onClick={handleLogout}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-slate-800 py-2 text-xs text-slate-200"
              >
                <LogOut className="h-3.5 w-3.5" /> 退出登录
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 lg:px-8 py-3.5 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <ShieldCheck className="h-4 w-4 text-blue-600" />
              <span>2025-2026学年春季学期</span>
            </div>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700 border border-emerald-200">
              <CheckCircle2 className="h-3.5 w-3.5" /> 动态防代签引擎在线
            </span>
            <span className="font-medium text-slate-700">{user.display_name}</span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  )
}
