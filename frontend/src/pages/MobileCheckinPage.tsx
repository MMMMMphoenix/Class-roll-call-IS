import React, { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CheckCircle2, QrCode, Smartphone, XCircle } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { apiRequest } from '@/lib/api'
import { Badge, Button, Card } from '@/components/ui/primitives'
import { getDeviceFingerprint, STATUS_BADGE } from '@/lib/utils'

export function MobileCheckinPage() {
  const { user } = useAuth()
  const [searchParams] = useSearchParams()
  const [sessionCode, setSessionCode] = useState(searchParams.get('s') || '')
  const [timeSlot, setTimeSlot] = useState(searchParams.get('t') || '')
  const [sig, setSig] = useState(searchParams.get('sig') || '')
  const [passcode, setPasscode] = useState('')
  const [result, setResult] = useState<any>(null)
  const [submitting, setSubmitting] = useState(false)
  const [myData, setMyData] = useState<any>(null)

  const loadMyRecords = () => {
    apiRequest<any>('/attendance/my-records').then(setMyData).catch(() => {})
  }

  useEffect(() => {
    loadMyRecords()
  }, [])

  const handleCheckin = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!sessionCode || !timeSlot || !sig) {
      setResult({ success: false, message: '请扫描教室大屏最新动态二维码进入本页面，或粘贴教师大屏的扫码链接参数' })
      return
    }
    setSubmitting(true)
    setResult(null)
    try {
      const res = await apiRequest<any>('/attendance/checkin', {
        method: 'POST',
        body: JSON.stringify({
          session_code: sessionCode.trim(),
          time_slot: Number(timeSlot),
          sig: sig.trim(),
          passcode: passcode.trim() || null,
          device_fingerprint: getDeviceFingerprint(),
        }),
      })
      setResult(res)
      if (res.success) loadMyRecords()
    } catch (err: any) {
      setResult({ success: false, message: err.message })
    } finally {
      setSubmitting(false)
    }
  }

  const handlePasteUrl = (raw: string) => {
    try {
      const u = new URL(raw)
      setSessionCode(u.searchParams.get('s') || '')
      setTimeSlot(u.searchParams.get('t') || '')
      setSig(u.searchParams.get('sig') || '')
    } catch {
      // ignore invalid url
    }
  }

  return (
    <div className="max-w-md mx-auto space-y-5">
      <Card className="overflow-hidden">
        <div className="bg-gradient-to-br from-blue-600 to-indigo-700 p-6 text-white text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 mb-3">
            <Smartphone className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold">学生移动端扫码签到</h1>
          <p className="text-xs text-blue-100 mt-1">
            {user?.display_name} · 学号 {user?.student?.student_no || user?.username} · {user?.student?.admin_class_name || ''}
          </p>
        </div>

        <form onSubmit={handleCheckin} className="p-6 space-y-4">
          {!searchParams.get('s') && (
            <div className="rounded-xl bg-blue-50 border border-blue-200 p-3.5 text-xs text-blue-800 space-y-2">
              <div className="font-semibold flex items-center gap-1.5">
                <QrCode className="h-4 w-4" /> 手机扫码自动填充 · 桌面演示可粘贴链接
              </div>
              <input
                type="text"
                placeholder="粘贴教师大屏「复制学生扫码链接」即可自动解析..."
                onChange={(e) => handlePasteUrl(e.target.value)}
                className="w-full rounded-lg border border-blue-200 bg-white px-3 py-2 text-xs text-slate-800"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">点名会话编码</label>
            <input
              required
              value={sessionCode}
              onChange={(e) => setSessionCode(e.target.value)}
              placeholder="如 ATT20260508-LIVE01"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-mono"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">动态时间槽</label>
              <input
                required
                value={timeSlot}
                onChange={(e) => setTimeSlot(e.target.value)}
                placeholder="扫码自动带入"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">HMAC 安全签名</label>
              <input
                required
                value={sig}
                onChange={(e) => setSig(e.target.value)}
                placeholder="扫码自动带入"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-mono"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">课堂口令（如大屏有显示则填写）</label>
            <input
              value={passcode}
              onChange={(e) => setPasscode(e.target.value)}
              placeholder="可选 4 位数字口令"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-mono tracking-widest"
            />
          </div>

          <Button type="submit" size="lg" className="w-full h-12 text-base" disabled={submitting}>
            {submitting ? '正在执行 6 层安全校验...' : '立即确认课堂签到'}
          </Button>

          {result && (
            <div
              className={`rounded-2xl border p-4 flex items-start gap-3 ${
                result.success ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-rose-50 border-rose-200 text-rose-900'
              }`}
            >
              {result.success ? (
                <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
              ) : (
                <XCircle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
              )}
              <div className="text-xs space-y-1">
                <div className="font-bold text-sm">{result.success ? '签到成功！' : '签到未通过'}</div>
                <div>{result.message}</div>
                {result.checkin_time && <div className="font-mono opacity-75">服务器权威时间：{result.checkin_time.replace('T', ' ')}</div>}
              </div>
            </div>
          )}
        </form>
      </Card>

      {myData && (
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold text-slate-900">我的近期出勤记录</h2>
            <span className="text-xs font-bold text-blue-600">出勤率 {myData.summary.attendance_rate}%</span>
          </div>
          <div className="space-y-2">
            {(myData.records || []).slice(0, 6).map((r: any) => {
              const b = STATUS_BADGE[r.status] || STATUS_BADGE.pending
              return (
                <div key={r.record_id} className="flex items-center justify-between rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{r.teaching_class_name}</div>
                    <div className="text-[11px] text-slate-400">{r.session_date}</div>
                  </div>
                  <Badge className={b.color}>{b.label}</Badge>
                </div>
              )
            })}
          </div>
        </Card>
      )}
    </div>
  )
}
