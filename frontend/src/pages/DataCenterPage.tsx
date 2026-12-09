import React, { useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  History,
  RotateCcw,
  Trash2,
  Upload,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { apiRequest, downloadFile } from '@/lib/api'
import { Badge, Button, Card } from '@/components/ui/primitives'

export function DataCenterPage() {
  const { user } = useAuth()
  const [subTab, setSubTab] = useState<'import' | 'recycle' | 'backup' | 'audit'>('import')
  const [entityType, setEntityType] = useState<'students' | 'teachers' | 'courses' | 'enrollments'>('students')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<any>(null)
  const [commitResult, setCommitResult] = useState<any>(null)
  const [errorMsg, setErrorMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [recycleItems, setRecycleItems] = useState<any[]>([])
  const [auditLogs, setAuditLogs] = useState<any[]>([])

  const loadRecycle = () => {
    if (user?.role === 'admin') {
      apiRequest<{ items: any[] }>('/data-center/recycle-bin').then((r) => setRecycleItems(r.items)).catch(() => {})
    }
  }
  const loadAudit = () => {
    apiRequest<any[]>('/data-center/audit-logs?limit=60').then(setAuditLogs).catch(() => {})
  }

  useEffect(() => {
    if (subTab === 'recycle') loadRecycle()
    if (subTab === 'audit') loadAudit()
  }, [subTab])

  const handleFileChange = async (file: File | null) => {
    setSelectedFile(file)
    setPreview(null)
    setCommitResult(null)
    setErrorMsg('')
    if (!file) return
    setBusy(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      const res = await apiRequest<any>(`/data-center/import/${entityType}/preview`, { method: 'POST', body: fd })
      setPreview(res)
    } catch (e: any) {
      setErrorMsg(e.message)
    } finally {
      setBusy(false)
    }
  }

  const handleCommit = async (skipErrors: boolean) => {
    if (!selectedFile) return
    setBusy(true)
    setErrorMsg('')
    try {
      const fd = new FormData()
      fd.append('file', selectedFile)
      const res = await apiRequest<any>(`/data-center/import/${entityType}/commit?skip_errors=${skipErrors}`, {
        method: 'POST',
        body: fd,
      })
      setCommitResult(res)
      setPreview(null)
    } catch (e: any) {
      setErrorMsg(e.message)
    } finally {
      setBusy(false)
    }
  }

  const handleRestore = async (table: string, id: number) => {
    await apiRequest('/data-center/recycle-bin/restore', {
      method: 'POST',
      body: JSON.stringify({ table, id }),
    })
    loadRecycle()
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
          <Database className="h-5 w-5 text-blue-600" />
          无门槛数据交互中心（专为无计算机经验用户打造）
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          全程零 SQL、零外键 ID：支持直接填写中文名称导入 Excel、逐行预检高亮报错、回收站防误删还原与一键整库备份
        </p>
      </div>

      {/* Sub-navigation */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          ['import', 'Excel 模板与批量预检导入', FileSpreadsheet],
          ...(user?.role === 'admin'
            ? [
                ['recycle', '防误删回收站', Trash2],
                ['backup', '一键数据备份与导出', Download],
              ]
            : []),
          ['audit', '操作审计追踪日志', History],
        ].map(([k, label, Icon]: any) => (
          <button
            key={k}
            onClick={() => setSubTab(k)}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-colors ${
              subTab === k ? 'bg-blue-600 text-white shadow-sm' : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {/* Tab 1: Guided Excel Import */}
      {subTab === 'import' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card className="p-6 space-y-5">
            <div>
              <div className="text-xs font-bold uppercase tracking-wider text-blue-600">第 1 步 · 选择数据类型</div>
              <div className="mt-3 grid grid-cols-2 gap-2">
                {(
                  [
                    ['students', '学生档案'],
                    ['teachers', '教师档案'],
                    ['courses', '课程主数据'],
                    ['enrollments', '选课名单'],
                  ] as const
                ).map(([k, lbl]) => (
                  <button
                    key={k}
                    onClick={() => { setEntityType(k); setPreview(null); setCommitResult(null); setSelectedFile(null) }}
                    className={`rounded-xl border px-3 py-2.5 text-sm font-semibold transition-all ${
                      entityType === k ? 'border-blue-600 bg-blue-50 text-blue-700' : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>

            <div className="border-t border-slate-100 pt-4">
              <div className="text-xs font-bold uppercase tracking-wider text-blue-600">第 2 步 · 下载标准中文模板</div>
              <p className="mt-1.5 text-xs text-slate-500">
                模板自带“参考代码”附表，支持直接填院系/行政班中文名称，无需记忆数字 ID。
              </p>
              <Button
                variant="outline"
                className="mt-3 w-full"
                onClick={() => downloadFile(`/data-center/templates/${entityType}`, `${entityType}_导入模板.xlsx`)}
              >
                <Download className="h-4 w-4" /> 一键下载 Excel 模板
              </Button>
            </div>

            <div className="border-t border-slate-100 pt-4">
              <div className="text-xs font-bold uppercase tracking-wider text-blue-600">第 3 步 · 上传表格自动预检</div>
              <label className="mt-3 flex flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-6 cursor-pointer hover:border-blue-400 hover:bg-blue-50/40 transition-colors">
                <Upload className="h-7 w-7 text-blue-500 mb-2" />
                <span className="text-xs font-semibold text-slate-700">
                  {selectedFile ? selectedFile.name : '点击选择填写好的 .xlsx 文件'}
                </span>
                <span className="text-[11px] text-slate-400 mt-1">上传后先干跑校验，确认无误再入库</span>
                <input
                  type="file"
                  accept=".xlsx"
                  className="hidden"
                  onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
                />
              </label>
            </div>
          </Card>

          <Card className="p-6 lg:col-span-2">
            <h2 className="text-base font-bold text-slate-900 mb-3">预检与校验结果预览</h2>
            {busy && <div className="py-12 text-center text-sm text-blue-600">正在逐行校验 Excel 数据，请稍候...</div>}
            {errorMsg && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-xs text-rose-700 font-medium">{errorMsg}</div>
            )}
            {commitResult && (
              <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-6 text-center space-y-2">
                <CheckCircle2 className="h-10 w-10 text-emerald-600 mx-auto" />
                <div className="text-base font-bold text-emerald-900">
                  导入成功！已安全入库 {commitResult.inserted} 条数据
                </div>
                <div className="text-xs text-emerald-700">
                  跳过错误 {commitResult.skipped_errors} 条 · 已同步开通登录账号并记录审计日志
                </div>
              </div>
            )}

            {!busy && !preview && !commitResult && !errorMsg && (
              <div className="py-16 text-center text-sm text-slate-400">
                请在左侧下载模板并上传 Excel 文件，系统将逐行展示校验详情与中文错误定位
              </div>
            )}

            {preview && (
              <div className="space-y-4">
                <div className="grid grid-cols-3 gap-3">
                  <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-200">
                    <div className="text-xs text-slate-500">解析总行数</div>
                    <div className="text-xl font-bold text-slate-900 mt-1">{preview.total_rows}</div>
                  </div>
                  <div className="rounded-xl bg-emerald-50 p-3.5 border border-emerald-200">
                    <div className="text-xs text-emerald-700">校验通过（可入库）</div>
                    <div className="text-xl font-bold text-emerald-700 mt-1">{preview.valid_count}</div>
                  </div>
                  <div className="rounded-xl bg-rose-50 p-3.5 border border-rose-200">
                    <div className="text-xs text-rose-700">发现错误行数</div>
                    <div className="text-xl font-bold text-rose-700 mt-1">{preview.error_count}</div>
                  </div>
                </div>

                {preview.errors.length > 0 && (
                  <div className="rounded-xl border border-rose-200 bg-rose-50/60 p-4 space-y-2 max-h-56 overflow-y-auto">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-rose-800">
                      <AlertCircle className="h-4 w-4" /> 错误行精准定位（请按中文提示修正）
                    </div>
                    {preview.errors.map((err: any) => (
                      <div key={err.row} className="rounded-lg bg-white px-3 py-2 text-xs border border-rose-100">
                        <span className="font-bold text-rose-700">第 {err.row} 行：</span>
                        <span className="text-slate-700">{err.reasons.join('；')}</span>
                      </div>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap justify-end gap-2.5 pt-2">
                  {preview.error_count === 0 && preview.valid_count > 0 && (
                    <Button variant="success" onClick={() => handleCommit(false)} disabled={busy}>
                      <CheckCircle2 className="h-4 w-4" /> 确认全部入库（{preview.valid_count} 条）
                    </Button>
                  )}
                  {preview.error_count > 0 && preview.valid_count > 0 && (
                    <Button variant="primary" onClick={() => handleCommit(true)} disabled={busy}>
                      跳过错误行，仅导入通过的 {preview.valid_count} 条
                    </Button>
                  )}
                </div>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Tab 2: Recycle Bin */}
      {subTab === 'recycle' && (
        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">防误删回收站（软删除记录一键还原）</h2>
            <Button size="sm" variant="outline" onClick={loadRecycle}>刷新</Button>
          </div>
          {recycleItems.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-400">回收站空空如也，当前无已删除数据</div>
          ) : (
            <div className="space-y-2.5">
              {recycleItems.map((it) => (
                <div key={`${it.table}-${it.id}`} className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge className="bg-slate-100 text-slate-700 border-slate-200">{it.entity_label}</Badge>
                      <span className="font-semibold text-sm text-slate-900">{it.display_name}</span>
                    </div>
                    <div className="text-xs text-slate-400 mt-1">删除时间：{it.deleted_at}</div>
                  </div>
                  <Button size="sm" variant="success" onClick={() => handleRestore(it.table, it.id)}>
                    <RotateCcw className="h-3.5 w-3.5" /> 一键还原
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Tab 3: One-Click Backup */}
      {subTab === 'backup' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="p-6 flex flex-col justify-between space-y-4">
            <div>
              <Badge className="bg-blue-50 text-blue-700 border-blue-200">推荐给教务归档</Badge>
              <h3 className="mt-3 text-lg font-bold text-slate-900">中文可读 Excel 全校总账簿</h3>
              <p className="mt-1.5 text-sm text-slate-500">
                一键导出包含「学生档案、教师档案、教学班与课程、正式考勤明细」4 个中文工作表的标准化 Excel 文件，双击即可查阅存档。
              </p>
            </div>
            <Button size="lg" onClick={() => downloadFile('/data-center/backup/excel', '智慧考勤系统_中文总账簿.xlsx')}>
              <FileSpreadsheet className="h-4 w-4" /> 下载中文 Excel 总账簿
            </Button>
          </Card>

          <Card className="p-6 flex flex-col justify-between space-y-4">
            <div>
              <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200">跨库容灾快照</Badge>
              <h3 className="mt-3 text-lg font-bold text-slate-900">一键整库脱敏 JSON 逻辑备份</h3>
              <p className="mt-1.5 text-sm text-slate-500">
                无需命令行 mysqldump，点一下即可导出涵盖 11 张核心业务表的结构化快照（自动剔除密码哈希与二维码密钥确保安全）。
              </p>
            </div>
            <Button size="lg" variant="secondary" onClick={() => downloadFile('/data-center/backup/json', '智慧考勤系统_整库快照.json')}>
              <Download className="h-4 w-4" /> 下载 JSON 整库快照
            </Button>
          </Card>
        </div>
      )}

      {/* Tab 4: Audit Logs */}
      {subTab === 'audit' && (
        <Card className="p-6">
          <h2 className="text-base font-bold text-slate-900 mb-4">关键操作审计轨迹（全流程可追溯）</h2>
          <div className="space-y-2.5">
            {auditLogs.map((log) => (
              <div key={log.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 px-4 py-3 text-xs">
                <div className="space-y-0.5">
                  <div className="font-semibold text-slate-800">{log.summary}</div>
                  <div className="text-slate-500">
                    操作人：{log.operator_name} ({log.operator_role}) · 模块：{log.module}/{log.action}
                  </div>
                </div>
                <div className="text-slate-400 font-mono shrink-0">{log.created_at.replace('T', ' ')}</div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}
