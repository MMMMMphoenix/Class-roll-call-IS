import React, { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertTriangle,
  Copy,
  Edit3,
  Maximize2,
  Minimize2,
  Play,
  QrCode,
  Radio,
  RefreshCw,
  ShieldAlert,
  Square,
} from 'lucide-react'
import { apiRequest } from '@/lib/api'
import { Badge, Button, Card, Modal } from '@/components/ui/primitives'
import { STATUS_BADGE } from '@/lib/utils'

export function AttendancePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [sessions, setSessions] = useState<any[]>([])
  const [options, setOptions] = useState<any>(null)
  const [activeCode, setActiveCode] = useState<string>(searchParams.get('session') || '')
  const [board, setBoard] = useState<any>(null)
  const [qrData, setQrData] = useState<any>(null)
  const [countdown, setCountdown] = useState<number>(15)
  const [projectorMode, setProjectorMode] = useState(false)
  const [statusFilter, setStatusFilter] = useState('all')
  const [searchText, setSearchText] = useState('')
  const [wsConnected, setWsConnected] = useState(false)
  const [copied, setCopied] = useState(false)

  // Modals
  const [startModal, setStartModal] = useState(false)
  const [startForm, setStartForm] = useState({
    teaching_class_id: '',
    duration_minutes: 10,
    late_grace_minutes: 15,
    qr_refresh_seconds: 15,
    passcode: '',
  })
  const [editModal, setEditModal] = useState<{ open: boolean; row: any; status: string; remark: string }>({
    open: false,
    row: null,
    status: 'present',
    remark: '',
  })
  const wsRef = useRef<WebSocket | null>(null)

  const loadSessions = async () => {
    const list = await apiRequest<any[]>('/attendance/sessions')
    setSessions(list)
    if (!activeCode && list.length > 0) {
      const openOne = list.find((s) => s.status === 'open') || list[0]
      setActiveCode(openOne.session_code)
    }
  }

  const loadBoard = async (code: string) => {
    if (!code) return
    try {
      const b = await apiRequest<any>(`/attendance/sessions/${code}`)
      setBoard(b)
      if (b.status === 'open') {
        const origin = encodeURIComponent(window.location.origin)
        const qr = await apiRequest<any>(`/attendance/sessions/${code}/qr?origin=${origin}`)
        setQrData(qr)
        setCountdown(qr.expires_in_seconds || qr.refresh_seconds || 15)
      } else {
        setQrData(null)
      }
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadSessions()
    apiRequest<any>('/academics/options').then((res) => {
      setOptions(res)
      if (res.teaching_classes?.[0]) {
        setStartForm((f) => ({ ...f, teaching_class_id: String(res.teaching_classes[0].id) }))
      }
    }).catch(() => {})
  }, [])

  useEffect(() => {
    if (!activeCode) return
    setSearchParams({ session: activeCode }, { replace: true })
    loadBoard(activeCode)

    // WebSocket live updates
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/sessions/${activeCode}`)
    wsRef.current = ws
    ws.onopen = () => setWsConnected(true)
    ws.onclose = () => setWsConnected(false)
    ws.onmessage = () => {
      loadBoard(activeCode)
    }
    return () => {
      ws.close()
    }
  }, [activeCode])

  // Auto-refresh dynamic QR every second countdown
  useEffect(() => {
    if (!board || board.status !== 'open' || !activeCode) return
    const timer = setInterval(() => {
      setCountdown((prev) => {
        if (prev <= 1) {
          const origin = encodeURIComponent(window.location.origin)
          apiRequest<any>(`/attendance/sessions/${activeCode}/qr?origin=${origin}`)
            .then((qr) => setQrData(qr))
            .catch(() => {})
          return qrData?.refresh_seconds || 15
        }
        return prev - 1
      })
    }, 1000)
    return () => clearInterval(timer)
  }, [board?.status, activeCode, qrData?.refresh_seconds])

  const handleStartSession = async (e: React.FormEvent) => {
    e.preventDefault()
    const created = await apiRequest<any>('/attendance/sessions', {
      method: 'POST',
      body: JSON.stringify({
        teaching_class_id: Number(startForm.teaching_class_id),
        duration_minutes: Number(startForm.duration_minutes),
        late_grace_minutes: Number(startForm.late_grace_minutes),
        qr_refresh_seconds: Number(startForm.qr_refresh_seconds),
        passcode: startForm.passcode.trim() || null,
      }),
    })
    setStartModal(false)
    await loadSessions()
    setActiveCode(created.session_code)
  }

  const handleCloseSession = async () => {
    if (!activeCode || !confirm('确定结束本次课堂点名吗？系统将自动把未签到学生结算为缺勤（已批请假自动核销）。')) return
    await apiRequest(`/attendance/sessions/${activeCode}/close`, { method: 'POST' })
    await loadSessions()
    await loadBoard(activeCode)
  }

  const handleManualSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editModal.row || !activeCode) return
    await apiRequest(`/attendance/sessions/${activeCode}/manual-record`, {
      method: 'POST',
      body: JSON.stringify({
        student_id: editModal.row.student_id,
        status: editModal.status,
        remark: editModal.remark,
      }),
    })
    setEditModal({ open: false, row: null, status: 'present', remark: '' })
    loadBoard(activeCode)
  }

  const copyCheckinUrl = () => {
    if (!qrData?.full_url) return
    navigator.clipboard?.writeText(qrData.full_url)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const filteredRoster = (board?.roster || []).filter((r: any) => {
    if (statusFilter !== 'all' && r.status !== statusFilter) return false
    if (searchText && !r.student_name.includes(searchText) && !r.student_no.includes(searchText)) return false
    return true
  })

  // Fullscreen Classroom Projector View
  if (projectorMode && board) {
    return (
      <div className="fixed inset-0 z-50 bg-slate-950 text-white flex flex-col p-8">
        <div className="flex items-center justify-between border-b border-slate-800 pb-5">
          <div>
            <div className="text-sm text-blue-400 font-semibold">{board.teaching_class_name}</div>
            <h1 className="text-3xl font-bold mt-1">{board.session_title}</h1>
          </div>
          <div className="flex items-center gap-4">
            <div className="text-right">
              <div className="text-xs text-slate-400">实时签到进度</div>
              <div className="text-3xl font-bold text-emerald-400">
                {board.counts.checked_in} / {board.counts.total}{' '}
                <span className="text-lg text-slate-300">({board.counts.attendance_rate}%)</span>
              </div>
            </div>
            <Button variant="outline" className="border-slate-700 bg-slate-900 text-white hover:bg-slate-800" onClick={() => setProjectorMode(false)}>
              <Minimize2 className="h-4 w-4" /> 退出投影大屏
            </Button>
          </div>
        </div>

        <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 gap-10 items-center max-w-6xl mx-auto w-full">
          <div className="flex flex-col items-center">
            {qrData?.qr_image_base64 ? (
              <div className="rounded-3xl bg-white p-6 shadow-2xl">
                <img src={qrData.qr_image_base64} alt="动态签到二维码" className="w-80 h-80 object-contain" />
              </div>
            ) : (
              <div className="w-80 h-80 rounded-3xl bg-slate-900 flex items-center justify-center text-slate-400">点名已结束</div>
            )}
            <div className="mt-6 flex items-center gap-4">
              <div className="rounded-xl bg-blue-600/20 border border-blue-500/40 px-4 py-2 text-sm">
                动态防代签刷新倒计时：<span className="font-mono font-bold text-blue-300 text-lg">{countdown}s</span>
              </div>
              {board.passcode && (
                <div className="rounded-xl bg-amber-500/20 border border-amber-400/40 px-4 py-2 text-sm">
                  课堂口令：<span className="font-mono font-bold text-amber-300 text-xl tracking-widest">{board.passcode}</span>
                </div>
              )}
            </div>
          </div>

          <div className="bg-slate-900/90 border border-slate-800 rounded-3xl p-6 h-[460px] flex flex-col">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2 text-base font-bold">
                <Radio className="h-4 w-4 text-emerald-400 animate-pulse" />
                实时签到动态榜单
              </div>
              <span className="text-xs text-slate-400">WebSocket 实时同步</span>
            </div>
            <div className="flex-1 overflow-y-auto space-y-2.5">
              {(board.live_feed || []).map((f: any) => (
                <div key={f.id} className="flex items-center justify-between rounded-xl bg-slate-800/80 px-4 py-3">
                  <div>
                    <div className="font-semibold text-sm">{f.student_name}</div>
                    <div className="text-xs text-slate-400 font-mono">{f.student_no}</div>
                  </div>
                  <div className="text-right">
                    <div className={`text-xs font-bold ${f.result_status === 'accepted' ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {f.result_status === 'accepted' ? '已签到' : f.reject_reason}
                    </div>
                    <div className="text-[11px] text-slate-400 font-mono">{f.attempted_at}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <QrCode className="h-5 w-5 text-blue-600" />
            课堂点名与动态防代签监控大屏
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            二维码每 15 秒自动 HMAC 签名轮换防截图转发 · 支持同设备多账号代签风控标红与人工理由修正
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {board?.status === 'open' && (
            <Button variant="secondary" onClick={() => setProjectorMode(true)}>
              <Maximize2 className="h-4 w-4" /> 全屏投影大屏
            </Button>
          )}
          <Button onClick={() => setStartModal(true)}>
            <Play className="h-4 w-4" /> 一键发起新点名
          </Button>
        </div>
      </div>

      {/* Session Selector Bar */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {sessions.slice(0, 8).map((s) => (
          <button
            key={s.session_code}
            onClick={() => setActiveCode(s.session_code)}
            className={`shrink-0 rounded-xl border px-3.5 py-2 text-left transition-all ${
              activeCode === s.session_code
                ? 'border-blue-600 bg-blue-50 text-blue-900 shadow-xs'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <div className="flex items-center gap-1.5 text-xs font-bold">
              <span>{s.session_title.slice(0, 18)}</span>
              {s.status === 'open' && <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />}
            </div>
            <div className="text-[11px] text-slate-500 mt-0.5">
              {s.session_date} · {s.stats.attendance_rate}%
            </div>
          </button>
        ))}
      </div>

      {board && (
        <>
          {/* KPI Strip */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <Card className="p-4">
              <div className="text-xs text-slate-500">应到总人数</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{board.counts.total}</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-emerald-600">已签到（正常/迟到）</div>
              <div className="text-2xl font-bold text-emerald-600 mt-1">
                {board.counts.checked_in} <span className="text-xs font-normal text-slate-400">({board.counts.present}/{board.counts.late})</span>
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-rose-600">未签 / 缺勤</div>
              <div className="text-2xl font-bold text-rose-600 mt-1">{board.counts.pending + board.counts.absent}</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-blue-600">实时出勤率</div>
              <div className="text-2xl font-bold text-blue-600 mt-1">{board.counts.attendance_rate}%</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-amber-600 flex items-center gap-1">
                <ShieldAlert className="h-3.5 w-3.5" /> 防代签风控提醒
              </div>
              <div className="text-2xl font-bold text-amber-600 mt-1">{board.counts.risk_flagged}</div>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Left: Dynamic QR Card */}
            <Card className="p-6 flex flex-col items-center text-center">
              <div className="w-full flex items-center justify-between mb-3">
                <Badge className={board.status === 'open' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-slate-100 text-slate-600 border-slate-200'}>
                  {board.status === 'open' ? '点名进行中' : '点名已结束'}
                </Badge>
                <span className="text-[11px] text-slate-400">
                  {wsConnected ? '● 实时连接已就绪' : '○ 自动同步中'}
                </span>
              </div>

              <div className="text-sm font-bold text-slate-900">{board.session_title}</div>
              <div className="text-xs text-slate-500 mt-0.5 font-mono">{board.session_code}</div>

              {board.status === 'open' && qrData?.qr_image_base64 ? (
                <>
                  <div className="mt-4 rounded-2xl border-2 border-blue-100 bg-white p-3 shadow-inner">
                    <img src={qrData.qr_image_base64} alt="动态二维码" className="w-52 h-52 object-contain" />
                  </div>
                  <div className="mt-3 w-full bg-slate-100 rounded-full h-1.5 overflow-hidden">
                    <div
                      className="bg-blue-600 h-full transition-all duration-1000"
                      style={{ width: `${(countdown / (qrData.refresh_seconds || 15)) * 100}%` }}
                    />
                  </div>
                  <div className="mt-2 text-xs text-slate-500 flex items-center gap-1">
                    <RefreshCw className="h-3 w-3 animate-spin" />
                    动态安全签名刷新倒计时 <strong className="text-blue-600 font-mono">{countdown}s</strong>
                  </div>

                  {board.passcode && (
                    <div className="mt-3 rounded-xl bg-amber-50 border border-amber-200 px-4 py-2 text-xs text-amber-900">
                      课堂口令：<strong className="font-mono text-base tracking-widest ml-1">{board.passcode}</strong>
                    </div>
                  )}

                  <div className="mt-4 flex flex-wrap justify-center gap-2 w-full">
                    <Button size="sm" variant="outline" onClick={copyCheckinUrl}>
                      <Copy className="h-3.5 w-3.5" /> {copied ? '已复制扫码链接' : '复制学生扫码链接'}
                    </Button>
                    <Button size="sm" variant="danger" onClick={handleCloseSession}>
                      <Square className="h-3.5 w-3.5" /> 结束并结算缺勤
                    </Button>
                  </div>
                </>
              ) : (
                <div className="my-10 rounded-2xl bg-slate-50 border border-slate-200 p-8 w-full text-xs text-slate-500">
                  本次点名已收口归档，二维码已自动失效。您仍可在右侧手动修正异常考勤。
                </div>
              )}
            </Card>

            {/* Right: Student Roster & Manual Override */}
            <Card className="p-6 lg:col-span-2 flex flex-col">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
                <h2 className="text-base font-bold text-slate-900">教学班学生签到明细</h2>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                    {[
                      ['all', '全部'],
                      ['present', '正常'],
                      ['late', '迟到'],
                      ['pending', '未签'],
                      ['absent', '缺勤'],
                    ].map(([k, lbl]) => (
                      <button
                        key={k}
                        onClick={() => setStatusFilter(k)}
                        className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                          statusFilter === k ? 'bg-blue-600 text-white' : 'text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        {lbl}
                      </button>
                    ))}
                  </div>
                  <input
                    value={searchText}
                    onChange={(e) => setSearchText(e.target.value)}
                    placeholder="搜索姓名/学号"
                    className="h-8 rounded-lg border border-slate-300 px-2.5 text-xs w-36"
                  />
                </div>
              </div>

              <div className="overflow-x-auto flex-1 max-h-[430px] overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2.5 px-3">学号</th>
                      <th className="py-2.5 px-3">姓名 / 班级</th>
                      <th className="py-2.5 px-3">状态</th>
                      <th className="py-2.5 px-3">签到时间</th>
                      <th className="py-2.5 px-3 text-right">操作</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredRoster.map((r: any) => {
                      const b = STATUS_BADGE[r.status] || STATUS_BADGE.pending
                      return (
                        <tr key={r.student_id} className="hover:bg-slate-50/70">
                          <td className="py-2.5 px-3 font-mono text-slate-700">{r.student_no}</td>
                          <td className="py-2.5 px-3">
                            <div className="font-semibold text-slate-900 flex items-center gap-1.5">
                              {r.student_name}
                              {r.risk_flagged && (
                                <span title={r.remark || '同设备代签风险'} className="text-amber-600 inline-flex items-center gap-0.5 text-[10px] bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded-full">
                                  <AlertTriangle className="h-3 w-3" /> 风控
                                </span>
                              )}
                            </div>
                            <div className="text-[11px] text-slate-400">{r.admin_class_name}</div>
                          </td>
                          <td className="py-2.5 px-3"><Badge className={b.color}>{b.label}</Badge></td>
                          <td className="py-2.5 px-3 font-mono text-slate-500">
                            {r.checkin_time ? r.checkin_time.replace('T', ' ').slice(11, 19) : '--:--:--'}
                          </td>
                          <td className="py-2.5 px-3 text-right">
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() =>
                                setEditModal({
                                  open: true,
                                  row: r,
                                  status: r.status === 'pending' ? 'present' : r.status,
                                  remark: r.remark || '课堂现场人工核实补录',
                                })
                              }
                            >
                              <Edit3 className="h-3.5 w-3.5" /> 修正
                            </Button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        </>
      )}

      {/* Start New Session Modal */}
      <Modal open={startModal} title="发起动态二维码课堂点名" onClose={() => setStartModal(false)}>
        <form onSubmit={handleStartSession} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold mb-1">选择授课教学班</label>
            <select
              value={startForm.teaching_class_id}
              onChange={(e) => setStartForm({ ...startForm, teaching_class_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {(options?.teaching_classes || []).map((tc: any) => (
                <option key={tc.id} value={tc.id}>{tc.name}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">正常窗口(分)</label>
              <input type="number" min={1} max={60} value={startForm.duration_minutes} onChange={(e) => setStartForm({ ...startForm, duration_minutes: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">迟到宽限(分)</label>
              <input type="number" min={0} max={60} value={startForm.late_grace_minutes} onChange={(e) => setStartForm({ ...startForm, late_grace_minutes: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">二维码刷新(秒)</label>
              <input type="number" min={5} max={60} value={startForm.qr_refresh_seconds} onChange={(e) => setStartForm({ ...startForm, qr_refresh_seconds: Number(e.target.value) })} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">可选课堂 4 位防代签口令（留空则仅扫码）</label>
            <input value={startForm.passcode} onChange={(e) => setStartForm({ ...startForm, passcode: e.target.value })} placeholder="如 2408" maxLength={8} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setStartModal(false)}>取消</Button>
            <Button type="submit">立即开启点名</Button>
          </div>
        </form>
      </Modal>

      {/* Manual Override Modal */}
      <Modal
        open={editModal.open}
        title={`人工修正考勤：${editModal.row?.student_name || ''} (${editModal.row?.student_no || ''})`}
        onClose={() => setEditModal({ open: false, row: null, status: 'present', remark: '' })}
      >
        <form onSubmit={handleManualSave} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold mb-1">目标考勤状态</label>
            <select
              value={editModal.status}
              onChange={(e) => setEditModal({ ...editModal, status: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="present">正常出勤</option>
              <option value="late">迟到</option>
              <option value="excused_leave">请假</option>
              <option value="absent">缺勤</option>
              <option value="early_leave">早退</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">修改理由（必填，将记入全站审计日志）</label>
            <input
              required
              minLength={2}
              value={editModal.remark}
              onChange={(e) => setEditModal({ ...editModal, remark: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setEditModal({ open: false, row: null, status: 'present', remark: '' })}>取消</Button>
            <Button type="submit">确认修正并留痕</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
