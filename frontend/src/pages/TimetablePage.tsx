import React, { useEffect, useState } from 'react'
import { AlertCircle, CalendarDays, MapPin, Plus, Users } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { apiRequest } from '@/lib/api'
import { Badge, Button, Card, Modal } from '@/components/ui/primitives'
import { WEEKDAYS } from '@/lib/utils'

const PERIOD_BLOCKS = [
  { label: '第 1-2 节', start: 1, end: 2, time: '08:00 - 09:40' },
  { label: '第 3-4 节', start: 3, end: 4, time: '10:00 - 11:40' },
  { label: '第 5-6 节', start: 5, end: 6, time: '14:00 - 15:40' },
  { label: '第 7-8 节', start: 7, end: 8, time: '16:00 - 17:40' },
  { label: '第 9-10 节', start: 9, end: 10, time: '19:00 - 20:40' },
]

const CARD_COLORS = [
  'bg-blue-50 border-blue-200 text-blue-900',
  'bg-emerald-50 border-emerald-200 text-emerald-900',
  'bg-violet-50 border-violet-200 text-violet-900',
  'bg-amber-50 border-amber-200 text-amber-900',
  'bg-rose-50 border-rose-200 text-rose-900',
]

export function TimetablePage() {
  const { user } = useAuth()
  const [week, setWeek] = useState<string>('')
  const [data, setData] = useState<{ slots: any[]; adjustments: any[] }>({ slots: [], adjustments: [] })
  const [options, setOptions] = useState<any>(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [form, setForm] = useState({
    teaching_class_id: '',
    weekday: 1,
    start_period: 1,
    end_period: 2,
    start_week: 1,
    end_week: 16,
    week_parity: 'all',
    classroom: '信息楼-A301',
  })
  const [conflicts, setConflicts] = useState<any[]>([])
  const [msg, setMsg] = useState('')

  const loadTimetable = () => {
    const q = week ? `?week=${week}` : ''
    apiRequest<any>(`/academics/timetable${q}`).then(setData).catch(() => {})
  }

  useEffect(() => {
    loadTimetable()
    apiRequest<any>('/academics/options').then((res) => {
      setOptions(res)
      if (res.teaching_classes?.length > 0 && !form.teaching_class_id) {
        setForm((f) => ({ ...f, teaching_class_id: String(res.teaching_classes[0].id) }))
      }
    }).catch(() => {})
  }, [week])

  const checkConflicts = async () => {
    if (!form.teaching_class_id) return
    setMsg('')
    try {
      const res = await apiRequest<any>('/academics/schedule-slots/check-conflicts', {
        method: 'POST',
        body: JSON.stringify({ ...form, teaching_class_id: Number(form.teaching_class_id) }),
      })
      setConflicts(res.conflicts || [])
      if (res.conflict_count === 0) setMsg('✅ 三维度检测通过：无教室冲突、无教师冲突、无学生时间重叠！')
    } catch (e: any) {
      setMsg(e.message)
    }
  }

  const handleCreateSlot = async (e: React.FormEvent) => {
    e.preventDefault()
    setMsg('')
    try {
      await apiRequest('/academics/schedule-slots', {
        method: 'POST',
        body: JSON.stringify({ ...form, teaching_class_id: Number(form.teaching_class_id), ignore_student_warnings: true }),
      })
      setModalOpen(false)
      setConflicts([])
      loadTimetable()
    } catch (err: any) {
      if (err.detail?.conflicts) setConflicts(err.detail.conflicts)
      setMsg(err.message)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <CalendarDays className="h-5 w-5 text-blue-600" />
            可视化周课表（支持单双周 & 调停补课）
          </h1>
          <p className="text-xs text-slate-500 mt-1">按当前登录角色自动呈现本人关联课表；管理员可新增排课并实时触发三维度冲突拦截</p>
        </div>

        <div className="flex items-center gap-2.5">
          <select
            value={week}
            onChange={(e) => setWeek(e.target.value)}
            className="h-9 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-700"
          >
            <option value="">全部教学周（总览）</option>
            {Array.from({ length: 18 }, (_, i) => i + 1).map((w) => (
              <option key={w} value={w}>
                第 {w} 周（{w % 2 === 1 ? '单周' : '双周'}）
              </option>
            ))}
          </select>

          {user?.role === 'admin' && (
            <Button onClick={() => { setConflicts([]); setMsg(''); setModalOpen(true) }}>
              <Plus className="h-4 w-4" /> 新增排课（含冲突检测）
            </Button>
          )}
        </div>
      </div>

      {/* Timetable Grid */}
      <Card className="overflow-x-auto">
        <table className="w-full min-w-[820px] border-collapse">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50/80">
              <th className="w-28 py-3 px-3 text-left text-xs font-semibold text-slate-500">节次 / 时间</th>
              {[1, 2, 3, 4, 5, 6, 7].map((d) => (
                <th key={d} className="py-3 px-2 text-center text-xs font-semibold text-slate-700">
                  {WEEKDAYS[d]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {PERIOD_BLOCKS.map((blk) => (
              <tr key={blk.label} className="border-b border-slate-100 last:border-0">
                <td className="py-4 px-3 align-top bg-slate-50/40">
                  <div className="text-xs font-bold text-slate-800">{blk.label}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">{blk.time}</div>
                </td>
                {[1, 2, 3, 4, 5, 6, 7].map((day) => {
                  const hits = data.slots.filter(
                    (s) => s.weekday === day && s.start_period <= blk.end && s.end_period >= blk.start
                  )
                  return (
                    <td key={day} className="p-1.5 align-top min-h-[96px] border-l border-slate-100">
                      <div className="space-y-1.5">
                        {hits.map((slot) => (
                          <div
                            key={slot.slot_id}
                            className={`rounded-xl border p-2.5 text-xs shadow-xs ${CARD_COLORS[slot.teaching_class_id % CARD_COLORS.length]}`}
                          >
                            <div className="font-bold leading-snug">{slot.course_name}</div>
                            <div className="mt-1 opacity-80 truncate">{slot.display_name}</div>
                            <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] opacity-85">
                              <span className="inline-flex items-center gap-0.5">
                                <MapPin className="h-3 w-3" /> {slot.classroom}
                              </span>
                              <span>
                                {slot.start_week}-{slot.end_week}周
                                {slot.week_parity === 'odd' ? '(单)' : slot.week_parity === 'even' ? '(双)' : ''}
                              </span>
                            </div>
                            <div className="mt-1 inline-flex items-center gap-1 text-[11px] opacity-80">
                              <Users className="h-3 w-3" /> {slot.teachers.join(' / ')}
                            </div>
                          </div>
                        ))}
                      </div>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {/* Schedule Adjustments */}
      {data.adjustments.length > 0 && (
        <Card className="p-5">
          <h3 className="text-sm font-bold text-slate-900 mb-3">近期调课 / 停课 / 补课通知</h3>
          <div className="space-y-2">
            {data.adjustments.map((a) => (
              <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-amber-50/70 border border-amber-200 px-4 py-2.5 text-xs">
                <div className="flex items-center gap-2">
                  <Badge className="bg-amber-100 text-amber-800 border-amber-300">
                    {a.adjust_type === 'reschedule' ? '调课' : a.adjust_type === 'cancel' ? '停课' : '补课'}
                  </Badge>
                  <span className="font-medium text-slate-800">{a.reason}</span>
                </div>
                <span className="text-slate-500">
                  原日期 {a.original_date || '-'} → 新日期 {a.new_date || '-'}（{a.new_classroom || '原教室'}）
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Create Schedule Slot Modal */}
      <Modal open={modalOpen} title="新增周课表排课（实时三维度冲突检测）" onClose={() => setModalOpen(false)}>
        <form onSubmit={handleCreateSlot} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">选择教学班</label>
            <select
              value={form.teaching_class_id}
              onChange={(e) => setForm({ ...form, teaching_class_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {(options?.teaching_classes || []).map((tc: any) => (
                <option key={tc.id} value={tc.id}>{tc.name} ({tc.code})</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">星期</label>
              <select value={form.weekday} onChange={(e) => setForm({ ...form, weekday: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                {[1, 2, 3, 4, 5, 6, 7].map((d) => <option key={d} value={d}>{WEEKDAYS[d]}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">开始节次</label>
              <input type="number" min={1} max={14} value={form.start_period} onChange={(e) => setForm({ ...form, start_period: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">结束节次</label>
              <input type="number" min={1} max={14} value={form.end_period} onChange={(e) => setForm({ ...form, end_period: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">起始周</label>
              <input type="number" min={1} max={30} value={form.start_week} onChange={(e) => setForm({ ...form, start_week: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">结束周</label>
              <input type="number" min={1} max={30} value={form.end_week} onChange={(e) => setForm({ ...form, end_week: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">单双周</label>
              <select value={form.week_parity} onChange={(e) => setForm({ ...form, week_parity: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="all">每周</option>
                <option value="odd">仅单周</option>
                <option value="even">仅双周</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">上课教室（如 信息楼-A301）</label>
            <input type="text" required value={form.classroom} onChange={(e) => setForm({ ...form, classroom: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>

          {conflicts.length > 0 && (
            <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 space-y-1.5">
              <div className="flex items-center gap-1.5 text-xs font-bold text-rose-700">
                <AlertCircle className="h-4 w-4" /> 检测到以下排课冲突：
              </div>
              {conflicts.map((c, i) => (
                <div key={i} className="text-xs text-rose-700">• {c.message}</div>
              ))}
            </div>
          )}

          {msg && conflicts.length === 0 && (
            <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-700 font-medium">{msg}</div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={checkConflicts}>先执行冲突预检</Button>
            <Button type="submit">保存排课</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
