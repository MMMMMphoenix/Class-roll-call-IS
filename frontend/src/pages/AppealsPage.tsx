import React, { useEffect, useState } from 'react'
import { Check, FileCheck2, Plus, X } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { apiRequest } from '@/lib/api'
import { Badge, Button, Card, Modal } from '@/components/ui/primitives'

export function AppealsPage() {
  const { user } = useAuth()
  const [appeals, setAppeals] = useState<any[]>([])
  const [options, setOptions] = useState<any>(null)
  const [myRecords, setMyRecords] = useState<any[]>([])
  const [modalOpen, setModalOpen] = useState(false)
  const [form, setForm] = useState({
    teaching_class_id: '',
    session_id: '',
    appeal_type: 'leave',
    target_date: new Date().toISOString().slice(0, 10),
    reason: '',
  })

  const load = () => {
    apiRequest<any[]>('/appeals').then(setAppeals).catch(() => {})
  }

  useEffect(() => {
    load()
    apiRequest<any>('/academics/options').then((res) => {
      setOptions(res)
      if (res.teaching_classes?.[0]) {
        setForm((f) => ({ ...f, teaching_class_id: String(res.teaching_classes[0].id) }))
      }
    }).catch(() => {})
    if (user?.role === 'student') {
      apiRequest<any>('/attendance/my-records').then((r) => setMyRecords(r.records || [])).catch(() => {})
    }
  }, [user])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    await apiRequest('/appeals', {
      method: 'POST',
      body: JSON.stringify({
        teaching_class_id: Number(form.teaching_class_id),
        session_id: form.appeal_type === 'makeup_checkin' && form.session_id ? Number(form.session_id) : null,
        appeal_type: form.appeal_type,
        target_date: form.target_date,
        reason: form.reason,
      }),
    })
    setModalOpen(false)
    setForm((f) => ({ ...f, reason: '' }))
    load()
  }

  const handleReview = async (id: number, decision: 'approved' | 'rejected') => {
    const comment = prompt(decision === 'approved' ? '请输入审批通过意见（可留空）：' : '请输入驳回原因：', decision === 'approved' ? '核实无误，同意' : '')
    if (comment === null) return
    await apiRequest(`/appeals/${id}/review`, {
      method: 'POST',
      body: JSON.stringify({ decision, review_comment: comment }),
    })
    load()
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <FileCheck2 className="h-5 w-5 text-blue-600" />
            请假申请与课后补签申诉审批中心
          </h1>
          <p className="text-xs text-slate-500 mt-1">教师审批通过后，系统将自动原子同步更新对应场次的正式考勤状态并写入审计日志</p>
        </div>
        {user?.role === 'student' && (
          <Button onClick={() => setModalOpen(true)}>
            <Plus className="h-4 w-4" /> 提交请假 / 补签申诉
          </Button>
        )}
      </div>

      <Card className="divide-y divide-slate-100">
        {appeals.map((a) => (
          <div key={a.id} className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge className={a.appeal_type === 'leave' ? 'bg-sky-50 text-sky-700 border-sky-200' : 'bg-violet-50 text-violet-700 border-violet-200'}>
                  {a.appeal_type === 'leave' ? '课前请假' : '课后补签申诉'}
                </Badge>
                <span className="font-bold text-sm text-slate-900">
                  {a.student_name} ({a.student_no})
                </span>
                <span className="text-xs text-slate-500">· {a.teaching_class_name}</span>
                <Badge
                  className={
                    a.status === 'approved'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : a.status === 'rejected'
                      ? 'bg-rose-50 text-rose-700 border-rose-200'
                      : 'bg-amber-50 text-amber-700 border-amber-200'
                  }
                >
                  {a.status === 'pending' ? '待审批' : a.status === 'approved' ? '已通过' : '已驳回'}
                </Badge>
              </div>
              <div className="text-sm text-slate-700">申请原因：{a.reason}</div>
              <div className="text-xs text-slate-400">
                对应日期：{a.target_date}
                {a.session_title ? ` · 关联场次：${a.session_title}` : ''}
                {a.review_comment ? ` · 审批意见：${a.review_comment}` : ''}
              </div>
            </div>

            {user?.role !== 'student' && a.status === 'pending' && (
              <div className="flex items-center gap-2 shrink-0">
                <Button size="sm" variant="success" onClick={() => handleReview(a.id, 'approved')}>
                  <Check className="h-3.5 w-3.5" /> 批准
                </Button>
                <Button size="sm" variant="danger" onClick={() => handleReview(a.id, 'rejected')}>
                  <X className="h-3.5 w-3.5" /> 驳回
                </Button>
              </div>
            )}
          </div>
        ))}
        {appeals.length === 0 && <div className="py-14 text-center text-sm text-slate-400">暂无请假或补签申诉记录</div>}
      </Card>

      <Modal open={modalOpen} title="在线提交请假 / 补签申诉" onClose={() => setModalOpen(false)}>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">申诉类型</label>
              <select value={form.appeal_type} onChange={(e) => setForm({ ...form, appeal_type: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="leave">课前请假</option>
                <option value="makeup_checkin">课后补签申诉</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">对应上课日期</label>
              <input type="date" required value={form.target_date} onChange={(e) => setForm({ ...form, target_date: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold mb-1">所属教学班</label>
            <select value={form.teaching_class_id} onChange={(e) => setForm({ ...form, teaching_class_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
              {(options?.teaching_classes || []).map((tc: any) => (
                <option key={tc.id} value={tc.id}>{tc.name}</option>
              ))}
            </select>
          </div>

          {form.appeal_type === 'makeup_checkin' && (
            <div>
              <label className="block text-xs font-semibold mb-1">关联点名场次</label>
              <select required value={form.session_id} onChange={(e) => setForm({ ...form, session_id: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="">请选择需补签的场次</option>
                {myRecords.filter((r) => r.status !== 'present').map((r) => (
                  <option key={r.record_id} value={r.session_id}>
                    {r.session_date} · {r.session_title}（当前：{r.status}）
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold mb-1">详细原因说明</label>
            <textarea required minLength={4} rows={3} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} placeholder="请清晰说明请假或未能扫码的原因..." className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>取消</Button>
            <Button type="submit">提交给任课教师</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
