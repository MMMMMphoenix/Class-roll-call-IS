import React, { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { GraduationCap, KeyRound, ShieldCheck, Sparkles, User } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { apiRequest } from '@/lib/api'
import { Button } from '@/components/ui/primitives'

interface DemoAccount {
  role: string
  label: string
  username: string
  password: string
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [demos, setDemos] = useState<DemoAccount[]>([])

  const redirectTo = new URLSearchParams(location.search).get('next') || '/'

  useEffect(() => {
    apiRequest<{ enabled: boolean; accounts: DemoAccount[] }>('/auth/demo-accounts')
      .then((res) => {
        if (res.enabled) setDemos(res.accounts)
      })
      .catch(() => {})
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const u = await login(username, password)
      if (redirectTo && redirectTo !== '/') {
        navigate(redirectTo, { replace: true })
      } else if (u.role === 'student') {
        navigate('/m/checkin', { replace: true })
      } else {
        navigate('/', { replace: true })
      }
    } catch (err: any) {
      setError(err.message || '登录失败')
    } finally {
      setSubmitting(false)
    }
  }

  const quickLogin = async (acc: DemoAccount) => {
    setUsername(acc.username)
    setPassword(acc.password)
    setError('')
    setSubmitting(true)
    try {
      const u = await login(acc.username, acc.password)
      if (redirectTo && redirectTo !== '/') navigate(redirectTo, { replace: true })
      else if (u.role === 'student') navigate('/m/checkin', { replace: true })
      else navigate('/', { replace: true })
    } catch (err: any) {
      setError(err.message || '登录失败')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      {/* Left Hero Panel */}
      <div className="hidden lg:flex flex-col justify-between bg-gradient-to-br from-slate-900 via-blue-950 to-indigo-950 p-12 text-white">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-blue-500/20 border border-blue-400/30">
            <GraduationCap className="h-6 w-6 text-blue-300" />
          </div>
          <div>
            <div className="text-lg font-bold tracking-tight">智慧课堂考勤与教学管理系统</div>
            <div className="text-xs text-blue-200/70">Smart Classroom Attendance & Academic Platform v2.0</div>
          </div>
        </div>

        <div className="space-y-6 max-w-lg">
          <h1 className="text-4xl font-bold leading-tight tracking-tight">
            更严谨的 3NF 教学模型，
            <br />
            <span className="text-blue-400">零门槛</span> 的非技术友好交互
          </h1>
          <p className="text-slate-300 text-sm leading-relaxed">
            专为高校复杂教学场景重构：原生支持合班授课、一课多师、单双周排课冲突检测、15 秒 HMAC 动态防代签二维码投影大屏，以及面向无计算机经验教师的傻瓜式 Excel 模板导入、回收站与一键备份中心。
          </p>
          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              ['HMAC 动态防代签', '15秒轮换签名 + 同机多号风控'],
              ['零 SQL 数据中心', '中文下拉 + Excel 逐行预检导入'],
              ['3NF 规范化模型', '18 张 MySQL 8.0 表支撑合班/跨选'],
              ['全闭环实时监控', 'WebSocket 大屏 + Excel/PDF 报表'],
            ].map(([t, d]) => (
              <div key={t} className="rounded-xl bg-white/5 border border-white/10 p-3.5">
                <div className="text-xs font-semibold text-blue-300">{t}</div>
                <div className="mt-1 text-xs text-slate-300">{d}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span>全链路 JWT RBAC 鉴权 · 服务端权威判时 · 关键操作全量审计追踪</span>
        </div>
      </div>

      {/* Right Login Card */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-2.5 justify-center">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-white">
              <GraduationCap className="h-5 w-5" />
            </div>
            <span className="font-bold text-lg text-slate-900">智慧课堂考勤系统</span>
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-xl shadow-slate-200/60">
            <h2 className="text-xl font-bold text-slate-900">欢迎登录</h2>
            <p className="mt-1 text-sm text-slate-500">请使用教务账号、教师工号或学生学号登录系统</p>

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">账号 / 工号 / 学号</label>
                <div className="relative">
                  <User className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="如 admin / T2021001 / 2024010101"
                    className="w-full rounded-xl border border-slate-300 bg-slate-50/50 pl-10 pr-4 py-2.5 text-sm focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">登录密码</label>
                <div className="relative">
                  <KeyRound className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="请输入登录密码"
                    className="w-full rounded-xl border border-slate-300 bg-slate-50/50 pl-10 pr-4 py-2.5 text-sm focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                </div>
              </div>

              {error && (
                <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-700 font-medium">
                  {error}
                </div>
              )}

              <Button type="submit" size="lg" className="w-full" disabled={submitting}>
                {submitting ? '正在安全登录...' : '立即登录'}
              </Button>
            </form>

            {demos.length > 0 && (
              <div className="mt-6 pt-5 border-t border-slate-100">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 mb-3">
                  <Sparkles className="h-3.5 w-3.5 text-amber-500" />
                  <span>演示模式 · 一键切换体验角色</span>
                </div>
                <div className="space-y-2">
                  {demos.map((acc) => (
                    <button
                      key={acc.username}
                      type="button"
                      disabled={submitting}
                      onClick={() => quickLogin(acc)}
                      className="w-full flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/80 px-3.5 py-2.5 text-left hover:border-blue-300 hover:bg-blue-50/50 transition-all"
                    >
                      <div>
                        <div className="text-xs font-semibold text-slate-800">{acc.label}</div>
                        <div className="text-[11px] text-slate-500 mt-0.5">
                          账号 {acc.username} · 密码 {acc.password}
                        </div>
                      </div>
                      <span className="text-xs font-medium text-blue-600">一键登录 →</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
