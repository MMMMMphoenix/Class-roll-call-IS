import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Database,
  FileCheck2,
  QrCode,
  Smartphone,
  Sparkles,
  Users,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { apiRequest } from '@/lib/api'
import { Badge, Button, Card } from '@/components/ui/primitives'
import { STATUS_BADGE } from '@/lib/utils'

export function DashboardPage() {
  const { user } = useAuth()
  const [analytics, setAnalytics] = useState<any>(null)
  const [sessions, setSessions] = useState<any[]>([])
  const [myRecords, setMyRecords] = useState<any>(null)
  const [tcs, setTcs] = useState<any[]>([])

  useEffect(() => {
    if (!user) return
    apiRequest<any[]>('/academics/teaching-classes').then(setTcs).catch(() => {})
    apiRequest<any[]>('/attendance/sessions').then(setSessions).catch(() => {})
    if (user.role === 'student') {
      apiRequest<any>('/attendance/my-records').then(setMyRecords).catch(() => {})
    } else {
      apiRequest<any>('/reports/overview').then(setAnalytics).catch(() => {})
    }
  }, [user])

  if (!user) return null

  const liveSessions = sessions.filter((s) => s.status === 'open')

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 rounded-2xl bg-gradient-to-r from-blue-600 via-blue-700 to-indigo-700 p-6 text-white shadow-lg shadow-blue-600/20">
        <div>
          <div className="text-xs font-medium text-blue-100">欢迎回来 · 智慧课堂考勤工作台</div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">你好，{user.display_name}</h1>
          <p className="mt-1 text-sm text-blue-100/90">
            {user.role === 'admin' && '您可以零代码管理全校学期课表、通过 Excel 批量导入师生，并实时监控全校出勤预警。'}
            {user.role === 'teacher' && '一键发起 15 秒动态防代签二维码点名、投屏实时监控、审批请假并导出标准报表。'}
            {user.role === 'student' && '支持手机扫码 2 秒完成课堂打卡、随时查阅个人出勤日历与在线提交请假申诉。'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          {user.role !== 'student' ? (
            <>
              <Link to="/attendance">
                <Button variant="secondary" size="lg" className="bg-white text-blue-700 hover:bg-blue-50">
                  <QrCode className="h-4 w-4" /> 进入点名与大屏
                </Button>
              </Link>
              <Link to="/data-center">
                <Button variant="outline" size="lg" className="border-white/30 bg-white/10 text-white hover:bg-white/20">
                  <Database className="h-4 w-4" /> 无门槛数据中心
                </Button>
              </Link>
            </>
          ) : (
            <Link to="/m/checkin">
              <Button variant="secondary" size="lg" className="bg-white text-blue-700 hover:bg-blue-50">
                <Smartphone className="h-4 w-4" /> 立即去扫码签到
              </Button>
            </Link>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      {user.role !== 'student' && analytics && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <Card className="p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>总体综合出勤率</span>
              <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            </div>
            <div className="mt-2 text-3xl font-bold text-slate-900">{analytics.summary.overall_rate}%</div>
            <div className="mt-1 text-xs text-slate-500">累计统计 {analytics.summary.total_sessions} 场课堂点名</div>
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>进行中点名会话</span>
              <QrCode className="h-4 w-4 text-blue-600" />
            </div>
            <div className="mt-2 text-3xl font-bold text-blue-600">{liveSessions.length}</div>
            <div className="mt-1 text-xs text-slate-500">正在教学班共 {tcs.length} 个</div>
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>低出勤预警人次</span>
              <AlertTriangle className="h-4 w-4 text-rose-500" />
            </div>
            <div className="mt-2 text-3xl font-bold text-rose-600">{analytics.summary.warning_count}</div>
            <div className="mt-1 text-xs text-slate-500">低于教学班预警阈值的学生</div>
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>待审批请假/补签</span>
              <FileCheck2 className="h-4 w-4 text-amber-500" />
            </div>
            <div className="mt-2 text-3xl font-bold text-amber-600">{analytics.summary.pending_appeals}</div>
            <div className="mt-1 text-xs text-slate-500">审批通过后自动同步考勤状态</div>
          </Card>
        </div>
      )}

      {/* Student KPI Cards */}
      {user.role === 'student' && myRecords && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Card className="p-5">
            <div className="text-xs text-slate-500">个人综合出勤率</div>
            <div className={`mt-2 text-3xl font-bold ${myRecords.summary.low_attendance_warning ? 'text-rose-600' : 'text-emerald-600'}`}>
              {myRecords.summary.attendance_rate}%
            </div>
            <div className="mt-1 text-xs text-slate-500">
              {myRecords.summary.low_attendance_warning ? '⚠️ 低于 80% 预警线' : '出勤状态良好'}
            </div>
          </Card>
          <Card className="p-5">
            <div className="text-xs text-slate-500">正常出勤</div>
            <div className="mt-2 text-3xl font-bold text-slate-900">{myRecords.summary.present}</div>
            <div className="mt-1 text-xs text-slate-500">共 {myRecords.summary.total} 次考勤</div>
          </Card>
          <Card className="p-5">
            <div className="text-xs text-slate-500">迟到 / 请假</div>
            <div className="mt-2 text-3xl font-bold text-amber-600">
              {myRecords.summary.late} / {myRecords.summary.excused_leave}
            </div>
            <div className="mt-1 text-xs text-slate-500">请假不计入缺勤</div>
          </Card>
          <Card className="p-5">
            <div className="text-xs text-slate-500">缺勤次数</div>
            <div className="mt-2 text-3xl font-bold text-rose-600">{myRecords.summary.absent}</div>
            <div className="mt-1 text-xs text-slate-500">有特殊情况可在线提交补签申诉</div>
          </Card>
        </div>
      )}

      {/* Guided Onboarding Wizard for Non-Technical Educators/Admins */}
      {user.role !== 'student' && (
        <Card className="p-6">
          <div className="flex items-center gap-2 mb-4">
            <Sparkles className="h-4 w-4 text-blue-600" />
            <h2 className="text-base font-bold text-slate-900">新学期零门槛开课向导（无需任何计算机/数据库基础）</h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            {[
              { step: '步骤 1', title: '确认当前学期与校历', desc: '设定开学日期与法定节假日', to: '/academics', icon: CalendarDays },
              { step: '步骤 2', title: 'Excel 一键批量导入', desc: '下载中文模板，拖拽上传自动校验', to: '/data-center', icon: Database },
              { step: '步骤 3', title: '组建教学班与排课', desc: '支持合班授课与实时三维度冲突拦截', to: '/timetable', icon: BookOpen },
              { step: '步骤 4', title: '发起大屏动态点名', desc: '15秒动态防代签二维码 + 自动出报表', to: '/attendance', icon: QrCode },
            ].map((s) => {
              const Icon = s.icon
              return (
                <Link
                  key={s.step}
                  to={s.to}
                  className="group rounded-xl border border-slate-200 bg-slate-50/60 p-4 hover:border-blue-400 hover:bg-blue-50/40 transition-all"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-blue-600">{s.step}</span>
                    <Icon className="h-4 w-4 text-slate-400 group-hover:text-blue-600" />
                  </div>
                  <div className="mt-2 text-sm font-semibold text-slate-900">{s.title}</div>
                  <div className="mt-1 text-xs text-slate-500">{s.desc}</div>
                  <div className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-blue-600">
                    立即前往 <ArrowRight className="h-3 w-3" />
                  </div>
                </Link>
              )
            })}
          </div>
        </Card>
      )}

      {/* Live Sessions & Warnings / Student Recent Records */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">
              {user.role === 'student' ? '我参与的近期课堂点名' : '近期点名场次动态'}
            </h2>
            <Link to={user.role === 'student' ? '/m/checkin' : '/attendance'} className="text-xs font-medium text-blue-600 hover:underline">
              查看全部 →
            </Link>
          </div>
          <div className="space-y-3">
            {sessions.slice(0, 5).map((s) => (
              <div key={s.session_code} className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/70 px-4 py-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="truncate text-sm font-semibold text-slate-800">{s.session_title}</span>
                    {s.status === 'open' ? (
                      <Badge className="bg-emerald-100 text-emerald-700 border-emerald-200">进行中</Badge>
                    ) : (
                      <Badge className="bg-slate-100 text-slate-600 border-slate-200">已结束</Badge>
                    )}
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    {s.teaching_class_name} · {s.session_date} · 出勤率 {s.stats.attendance_rate}%
                  </div>
                </div>
                {user.role !== 'student' && (
                  <Link to={`/attendance?session=${s.session_code}`}>
                    <Button size="sm" variant={s.status === 'open' ? 'primary' : 'outline'}>
                      {s.status === 'open' ? '进入监控' : '详情'}
                    </Button>
                  </Link>
                )}
              </div>
            ))}
            {sessions.length === 0 && <div className="py-8 text-center text-sm text-slate-400">暂无点名记录</div>}
          </div>
        </Card>

        {user.role !== 'student' ? (
          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-rose-500" />
                <h2 className="text-base font-bold text-slate-900">低出勤率预警名单</h2>
              </div>
              <Link to="/analytics" className="text-xs font-medium text-blue-600 hover:underline">
                完整报表与导出 →
              </Link>
            </div>
            <div className="space-y-2.5">
              {(analytics?.warnings || []).slice(0, 6).map((w: any) => (
                <div key={`${w.student_id}-${w.teaching_class_id}`} className="flex items-center justify-between rounded-xl border border-rose-100 bg-rose-50/40 px-4 py-3">
                  <div>
                    <div className="text-sm font-semibold text-slate-900">
                      {w.student_name} <span className="text-xs font-normal text-slate-500">({w.student_no} · {w.admin_class_name})</span>
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5">{w.teaching_class_name} · 缺勤 {w.absent} 次</div>
                  </div>
                  <Badge className="bg-rose-100 text-rose-700 border-rose-200 font-bold">{w.attendance_rate}%</Badge>
                </div>
              ))}
              {(!analytics?.warnings || analytics.warnings.length === 0) && (
                <div className="py-10 text-center text-sm text-emerald-600">太棒了，当前无低于预警线的学生！</div>
              )}
            </div>
          </Card>
        ) : (
          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-blue-600" />
                <h2 className="text-base font-bold text-slate-900">我的近期考勤流水</h2>
              </div>
              <Link to="/appeals" className="text-xs font-medium text-blue-600 hover:underline">
                请假 / 补签申诉 →
              </Link>
            </div>
            <div className="space-y-2.5">
              {(myRecords?.records || []).slice(0, 6).map((r: any) => {
                const badge = STATUS_BADGE[r.status] || STATUS_BADGE.pending
                return (
                  <div key={r.record_id} className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/70 px-4 py-3">
                    <div>
                      <div className="text-sm font-semibold text-slate-800">{r.teaching_class_name}</div>
                      <div className="text-xs text-slate-500 mt-0.5">{r.session_title} · {r.session_date}</div>
                    </div>
                    <Badge className={badge.color}>{badge.label}</Badge>
                  </div>
                )
              })}
            </div>
          </Card>
        )}
      </div>
    </div>
  )
}
