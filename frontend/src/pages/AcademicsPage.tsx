import React, { useEffect, useState } from 'react'
import { BookOpen, Plus, Search, Trash2, Users } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { apiRequest } from '@/lib/api'
import { Badge, Button, Card, Modal } from '@/components/ui/primitives'

type TabKey = 'teaching_classes' | 'students' | 'teachers' | 'courses' | 'terms'

export function AcademicsPage() {
  const { user } = useAuth()
  const [tab, setTab] = useState<TabKey>('teaching_classes')
  const [options, setOptions] = useState<any>(null)
  const [items, setItems] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [rosterModal, setRosterModal] = useState<{ open: boolean; tc: any; rows: any[] }>({ open: false, tc: null, rows: [] })
  const [feedback, setFeedback] = useState('')

  // Form state for adding student / teaching class / course
  const [stuForm, setStuForm] = useState({ student_no: '', student_name: '', department_id: '', admin_class_id: '', enrollment_year: 2024, gender: 'male' })
  const [tcForm, setTcForm] = useState({ term_id: '', course_id: '', display_name: '', capacity: 60, teacher_ids: [] as number[], admin_class_ids: [] as number[] })
  const [courseForm, setCourseForm] = useState({ course_code: '', course_name: '', department_id: '', course_type: 'required', credits: 2.0, total_hours: 32 })

  const loadTab = () => {
    const map: Record<TabKey, string> = {
      teaching_classes: '/academics/teaching-classes',
      students: `/academics/students${search ? `?q=${encodeURIComponent(search)}` : ''}`,
      teachers: `/academics/teachers${search ? `?q=${encodeURIComponent(search)}` : ''}`,
      courses: '/academics/courses',
      terms: '/academics/terms',
    }
    apiRequest<any[]>(map[tab]).then(setItems).catch(() => setItems([]))
  }

  useEffect(() => {
    apiRequest<any>('/academics/options').then((res) => {
      setOptions(res)
      if (res.departments?.[0]) {
        setStuForm((f) => ({ ...f, department_id: String(res.departments[0].id), admin_class_id: String(res.admin_classes?.[0]?.id || '') }))
        setCourseForm((f) => ({ ...f, department_id: String(res.departments[0].id) }))
      }
      if (res.terms?.[0] && res.courses?.[0]) {
        const activeTerm = res.terms.find((t: any) => t.status === 'active') || res.terms[0]
        setTcForm((f) => ({ ...f, term_id: String(activeTerm.id), course_id: String(res.courses[0].id) }))
      }
    }).catch(() => {})
  }, [])

  useEffect(() => {
    loadTab()
  }, [tab, search])

  const handleSoftDelete = async (tableKey: string, id: number, label: string) => {
    if (!confirm(`确定将「${label}」移入回收站吗？（随时可在无门槛数据中心一键还原）`)) return
    try {
      await apiRequest(`/academics/${tableKey}/${id}`, { method: 'DELETE' })
      setFeedback(`已安全移入回收站：「${label}」`)
      loadTab()
    } catch (e: any) {
      setFeedback(e.message)
    }
  }

  const openRoster = async (tc: any) => {
    const rows = await apiRequest<any[]>(`/academics/teaching-classes/${tc.id}/enrollments`)
    setRosterModal({ open: true, tc, rows })
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setFeedback('')
    try {
      if (tab === 'students') {
        await apiRequest('/academics/students', {
          method: 'POST',
          body: JSON.stringify({ ...stuForm, department_id: Number(stuForm.department_id), admin_class_id: Number(stuForm.admin_class_id) }),
        })
      } else if (tab === 'teaching_classes') {
        await apiRequest('/academics/teaching-classes', {
          method: 'POST',
          body: JSON.stringify({ ...tcForm, term_id: Number(tcForm.term_id), course_id: Number(tcForm.course_id) }),
        })
      } else if (tab === 'courses') {
        await apiRequest('/academics/courses', {
          method: 'POST',
          body: JSON.stringify({ ...courseForm, department_id: Number(courseForm.department_id) }),
        })
      }
      setModalOpen(false)
      setFeedback('新增成功！已自动写入审计日志。')
      loadTab()
    } catch (err: any) {
      setFeedback(err.message)
    }
  }

  const isAdmin = user?.role === 'admin'

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-blue-600" />
            教务档案与教学班管理（零外键 ID 中文直选）
          </h1>
          <p className="text-xs text-slate-500 mt-1">支持合班授课、一课多师、跨专业选课；所有删除均采用安全软删除，可在回收站一键恢复</p>
        </div>

        <div className="flex items-center gap-2">
          {(tab === 'students' || tab === 'teachers') && (
            <div className="relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="搜索姓名或学工号..."
                className="h-9 rounded-lg border border-slate-300 bg-white pl-9 pr-3 text-sm"
              />
            </div>
          )}
          {isAdmin && (tab === 'teaching_classes' || tab === 'students' || tab === 'courses') && (
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" /> 新增{tab === 'teaching_classes' ? '教学班' : tab === 'students' ? '学生' : '课程'}
            </Button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {(
          [
            ['teaching_classes', '教学班与选课'],
            ['students', '学生档案'],
            ['teachers', '教师档案'],
            ['courses', '课程主数据'],
            ['terms', '学期与校历'],
          ] as Array<[TabKey, string]>
        ).map(([k, label]) => (
          <button
            key={k}
            onClick={() => { setTab(k); setFeedback('') }}
            className={`rounded-xl px-4 py-2 text-sm font-medium transition-colors ${
              tab === k ? 'bg-blue-600 text-white shadow-sm' : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {feedback && (
        <div className="rounded-xl bg-blue-50 border border-blue-200 px-4 py-2.5 text-xs font-medium text-blue-800">{feedback}</div>
      )}

      {/* Table Card */}
      <Card className="overflow-x-auto">
        {tab === 'teaching_classes' && (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">教学班名称 / 编码</th>
                <th className="py-3 px-4">所属学期</th>
                <th className="py-3 px-4">授课教师（支持一课多师）</th>
                <th className="py-3 px-4">在册人数</th>
                <th className="py-3 px-4">预警阈值</th>
                <th className="py-3 px-4 text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((tc) => (
                <tr key={tc.id} className="hover:bg-slate-50/70">
                  <td className="py-3.5 px-4">
                    <div className="font-semibold text-slate-900">{tc.display_name}</div>
                    <div className="text-xs text-slate-400 font-mono mt-0.5">{tc.class_instance_code}</div>
                  </td>
                  <td className="py-3.5 px-4 text-xs text-slate-600">{tc.term_name}</td>
                  <td className="py-3.5 px-4">
                    <div className="flex flex-wrap gap-1.5">
                      {(tc.teachers || []).map((t: any) => (
                        <Badge key={t.teacher_id} className="bg-blue-50 text-blue-700 border-blue-200">
                          {t.teacher_name} ({t.teacher_role === 'primary' ? '主讲' : '实验'})
                        </Badge>
                      ))}
                    </div>
                  </td>
                  <td className="py-3.5 px-4 font-medium">{tc.enrolled_count} / {tc.capacity}</td>
                  <td className="py-3.5 px-4 text-xs">{tc.warning_threshold}%</td>
                  <td className="py-3.5 px-4 text-right space-x-2">
                    <Button size="sm" variant="outline" onClick={() => openRoster(tc)}>
                      <Users className="h-3.5 w-3.5" /> 名单
                    </Button>
                    {isAdmin && (
                      <Button size="sm" variant="ghost" className="text-rose-600" onClick={() => handleSoftDelete('teaching_classes', tc.id, tc.display_name)}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === 'students' && (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">学号（CD07）</th>
                <th className="py-3 px-4">姓名</th>
                <th className="py-3 px-4">所属院系</th>
                <th className="py-3 px-4">行政班</th>
                <th className="py-3 px-4">年级</th>
                <th className="py-3 px-4">学籍</th>
                {isAdmin && <th className="py-3 px-4 text-right">操作</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/70">
                  <td className="py-3 px-4 font-mono text-xs font-semibold text-slate-800">{s.student_no}</td>
                  <td className="py-3 px-4 font-medium text-slate-900">{s.student_name}</td>
                  <td className="py-3 px-4 text-xs text-slate-600">{s.department_name}</td>
                  <td className="py-3 px-4 text-xs">{s.admin_class_name}</td>
                  <td className="py-3 px-4 text-xs">{s.enrollment_year}</td>
                  <td className="py-3 px-4"><Badge className="bg-emerald-50 text-emerald-700 border-emerald-200">在读</Badge></td>
                  {isAdmin && (
                    <td className="py-3 px-4 text-right">
                      <Button size="sm" variant="ghost" className="text-rose-600" onClick={() => handleSoftDelete('students', s.id, s.student_name)}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === 'teachers' && (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">教师工号（CD06）</th>
                <th className="py-3 px-4">姓名</th>
                <th className="py-3 px-4">所属院系</th>
                <th className="py-3 px-4">职称</th>
                <th className="py-3 px-4">办公地点</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((t) => (
                <tr key={t.id} className="hover:bg-slate-50/70">
                  <td className="py-3 px-4 font-mono text-xs font-semibold">{t.teacher_no}</td>
                  <td className="py-3 px-4 font-medium text-slate-900">{t.teacher_name}</td>
                  <td className="py-3 px-4 text-xs text-slate-600">{t.department_name}</td>
                  <td className="py-3 px-4"><Badge className="bg-slate-100 text-slate-700 border-slate-200">{t.title || '教师'}</Badge></td>
                  <td className="py-3 px-4 text-xs text-slate-500">{t.office_location || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === 'courses' && (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">课程主编码（CD04）</th>
                <th className="py-3 px-4">课程名称</th>
                <th className="py-3 px-4">开课院系</th>
                <th className="py-3 px-4">性质</th>
                <th className="py-3 px-4">学分 / 学时</th>
                {isAdmin && <th className="py-3 px-4 text-right">操作</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/70">
                  <td className="py-3 px-4 font-mono text-xs font-semibold">{c.course_code}</td>
                  <td className="py-3 px-4 font-medium text-slate-900">{c.course_name}</td>
                  <td className="py-3 px-4 text-xs text-slate-600">{c.department_name}</td>
                  <td className="py-3 px-4">
                    <Badge className="bg-blue-50 text-blue-700 border-blue-200">
                      {c.course_type === 'required' ? '必修' : c.course_type === 'elective' ? '选修' : '实践'}
                    </Badge>
                  </td>
                  <td className="py-3 px-4 text-xs">{c.credits} 学分 / {c.total_hours} 学时</td>
                  {isAdmin && (
                    <td className="py-3 px-4 text-right">
                      <Button size="sm" variant="ghost" className="text-rose-600" onClick={() => handleSoftDelete('courses', c.id, c.course_name)}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === 'terms' && (
          <div className="p-5 space-y-4">
            {items.map((t) => (
              <div key={t.id} className="rounded-xl border border-slate-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900">{t.term_name}</span>
                    <span className="text-xs font-mono text-slate-500">({t.term_code})</span>
                    {t.status === 'active' ? (
                      <Badge className="bg-emerald-100 text-emerald-700 border-emerald-200">当前生效学期</Badge>
                    ) : (
                      <Badge className="bg-slate-100 text-slate-600 border-slate-200">{t.status === 'archived' ? '已归档' : '筹备中'}</Badge>
                    )}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {t.start_date} 至 {t.end_date} · 共 {t.total_weeks} 教学周
                  </div>
                  {t.calendar_overrides?.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {t.calendar_overrides.map((o: any) => (
                        <Badge key={o.id} className="bg-amber-50 text-amber-800 border-amber-200">
                          {o.calendar_date} · {o.label}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Roster Modal */}
      <Modal
        open={rosterModal.open}
        title={`教学班在册名单：${rosterModal.tc?.display_name || ''}`}
        onClose={() => setRosterModal({ open: false, tc: null, rows: [] })}
        widthClass="max-w-2xl"
      >
        <div className="text-xs text-slate-500 mb-3">共 {rosterModal.rows.length} 名在册学生</div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
            <tr>
              <th className="py-2 px-3">学号</th>
              <th className="py-2 px-3">姓名</th>
              <th className="py-2 px-3">行政班</th>
              <th className="py-2 px-3">状态</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rosterModal.rows.map((r) => (
              <tr key={r.enrollment_id}>
                <td className="py-2 px-3 font-mono">{r.student_no}</td>
                <td className="py-2 px-3 font-medium">{r.student_name}</td>
                <td className="py-2 px-3">{r.admin_class_name}</td>
                <td className="py-2 px-3"><Badge className="bg-emerald-50 text-emerald-700 border-emerald-200">{r.enroll_status}</Badge></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Modal>

      {/* Create Entity Modal */}
      <Modal open={modalOpen} title={`新增${tab === 'teaching_classes' ? '教学班' : tab === 'students' ? '学生档案' : '课程主数据'}`} onClose={() => setModalOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          {tab === 'students' && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">学号（10位数字）</label>
                  <input required value={stuForm.student_no} onChange={(e) => setStuForm({ ...stuForm, student_no: e.target.value })} placeholder="如 2024010188" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">姓名</label>
                  <input required value={stuForm.student_name} onChange={(e) => setStuForm({ ...stuForm, student_name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">所属院系</label>
                  <select value={stuForm.department_id} onChange={(e) => setStuForm({ ...stuForm, department_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    {(options?.departments || []).map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">所属行政班</label>
                  <select value={stuForm.admin_class_id} onChange={(e) => setStuForm({ ...stuForm, admin_class_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    {(options?.admin_classes || []).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </div>
              </div>
            </>
          )}

          {tab === 'courses' && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">课程主编码（如 CS01-X020）</label>
                  <input required value={courseForm.course_code} onChange={(e) => setCourseForm({ ...courseForm, course_code: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">课程名称</label>
                  <input required value={courseForm.course_name} onChange={(e) => setCourseForm({ ...courseForm, course_name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">开课院系</label>
                  <select value={courseForm.department_id} onChange={(e) => setCourseForm({ ...courseForm, department_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    {(options?.departments || []).map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">学分</label>
                  <input type="number" step="0.5" value={courseForm.credits} onChange={(e) => setCourseForm({ ...courseForm, credits: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">总学时</label>
                  <input type="number" value={courseForm.total_hours} onChange={(e) => setCourseForm({ ...courseForm, total_hours: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
              </div>
            </>
          )}

          {tab === 'teaching_classes' && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">开课学期</label>
                  <select value={tcForm.term_id} onChange={(e) => setTcForm({ ...tcForm, term_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    {(options?.terms || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">关联课程</label>
                  <select value={tcForm.course_id} onChange={(e) => setTcForm({ ...tcForm, course_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    {(options?.courses || []).map((c: any) => <option key={c.id} value={c.id}>{c.name} ({c.code})</option>)}
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">教学班展示名（如 操作系统-计科2401班）</label>
                <input required value={tcForm.display_name} onChange={(e) => setTcForm({ ...tcForm, display_name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">指派授课教师（可多选，第一位为主讲）</label>
                <div className="flex flex-wrap gap-2">
                  {(options?.teachers || []).map((t: any) => {
                    const checked = tcForm.teacher_ids.includes(t.id)
                    return (
                      <button
                        type="button"
                        key={t.id}
                        onClick={() =>
                          setTcForm((f) => ({
                            ...f,
                            teacher_ids: checked ? f.teacher_ids.filter((x) => x !== t.id) : [...f.teacher_ids, t.id],
                          }))
                        }
                        className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${checked ? 'bg-blue-600 text-white border-blue-600' : 'bg-slate-50 text-slate-700 border-slate-200'}`}
                      >
                        {t.name} ({t.teacher_no})
                      </button>
                    )
                  })}
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">一键整班入班（可选，支持合班多选）</label>
                <div className="flex flex-wrap gap-2">
                  {(options?.admin_classes || []).map((c: any) => {
                    const checked = tcForm.admin_class_ids.includes(c.id)
                    return (
                      <button
                        type="button"
                        key={c.id}
                        onClick={() =>
                          setTcForm((f) => ({
                            ...f,
                            admin_class_ids: checked ? f.admin_class_ids.filter((x) => x !== c.id) : [...f.admin_class_ids, c.id],
                          }))
                        }
                        className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${checked ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-slate-50 text-slate-700 border-slate-200'}`}
                      >
                        {c.name}
                      </button>
                    )
                  })}
                </div>
              </div>
            </>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>取消</Button>
            <Button type="submit">保存提交</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
