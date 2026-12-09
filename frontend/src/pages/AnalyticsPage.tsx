import React, { useEffect, useRef, useState } from 'react'
import * as echarts from 'echarts'
import { AlertTriangle, BarChart3, FileSpreadsheet, FileText } from 'lucide-react'
import { apiRequest, downloadFile } from '@/lib/api'
import { Badge, Button, Card } from '@/components/ui/primitives'

export function AnalyticsPage() {
  const [options, setOptions] = useState<any>(null)
  const [selectedTc, setSelectedTc] = useState<string>('')
  const [data, setData] = useState<any>(null)
  const trendRef = useRef<HTMLDivElement>(null)
  const pieRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    apiRequest<any>('/academics/options').then(setOptions).catch(() => {})
  }, [])

  useEffect(() => {
    const q = selectedTc ? `?teaching_class_id=${selectedTc}` : ''
    apiRequest<any>(`/reports/overview${q}`).then(setData).catch(() => {})
  }, [selectedTc])

  useEffect(() => {
    if (!data) return
    let c1: echarts.ECharts | null = null
    let c2: echarts.ECharts | null = null

    if (trendRef.current) {
      c1 = echarts.init(trendRef.current)
      const trends = data.session_trends || []
      c1.setOption({
        tooltip: { trigger: 'axis' },
        grid: { left: 45, right: 20, top: 30, bottom: 35 },
        xAxis: {
          type: 'category',
          data: trends.map((t: any) => t.session_date),
          axisLabel: { color: '#64748b', fontSize: 11 },
        },
        yAxis: {
          type: 'value',
          min: 0,
          max: 100,
          axisLabel: { formatter: '{value}%', color: '#64748b', fontSize: 11 },
        },
        series: [
          {
            name: '出勤率',
            type: 'line',
            smooth: true,
            symbolSize: 8,
            itemStyle: { color: '#2563eb' },
            areaStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: 'rgba(37,99,235,0.28)' },
                { offset: 1, color: 'rgba(37,99,235,0.02)' },
              ]),
            },
            data: trends.map((t: any) => t.attendance_rate),
          },
        ],
      })
    }

    if (pieRef.current) {
      c2 = echarts.init(pieRef.current)
      const s = data.summary
      c2.setOption({
        tooltip: { trigger: 'item', formatter: '{b}: {c} 人次 ({d}%)' },
        legend: { bottom: 0, textStyle: { color: '#475569', fontSize: 11 } },
        series: [
          {
            type: 'pie',
            radius: ['45%', '72%'],
            center: ['50%', '44%'],
            itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
            label: { show: false },
            data: [
              { value: s.present, name: '正常出勤', itemStyle: { color: '#10b981' } },
              { value: s.late, name: '迟到', itemStyle: { color: '#f59e0b' } },
              { value: s.excused_leave, name: '请假', itemStyle: { color: '#0ea5e9' } },
              { value: s.absent, name: '缺勤', itemStyle: { color: '#ef4444' } },
            ],
          },
        ],
      })
    }

    const onResize = () => {
      c1?.resize()
      c2?.resize()
    }
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      c1?.dispose()
      c2?.dispose()
    }
  }, [data])

  const exportQuery = selectedTc ? `?teaching_class_id=${selectedTc}` : ''

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-blue-600" />
            多维度考勤统计分析、低出勤预警与标准报表导出
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            原生 Python + ECharts 交互分析（彻底替代原报告割裂的 R 语言方案）· 支持一键导出 Excel & A4 中文 PDF
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedTc}
            onChange={(e) => setSelectedTc(e.target.value)}
            className="h-9 rounded-lg border border-slate-300 bg-white px-3 text-sm"
          >
            <option value="">全部教学班</option>
            {(options?.teaching_classes || []).map((tc: any) => (
              <option key={tc.id} value={tc.id}>{tc.name}</option>
            ))}
          </select>
          <Button variant="success" onClick={() => downloadFile(`/reports/export/excel${exportQuery}`, '考勤统计报表.xlsx')}>
            <FileSpreadsheet className="h-4 w-4" /> 导出 Excel
          </Button>
          <Button variant="secondary" onClick={() => downloadFile(`/reports/export/pdf${exportQuery}`, '考勤统计报表.pdf')}>
            <FileText className="h-4 w-4" /> 导出 PDF
          </Button>
        </div>
      </div>

      {/* ECharts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-6 lg:col-span-2">
          <h2 className="text-sm font-bold text-slate-900 mb-2">各场次课堂出勤率变化趋势</h2>
          <div ref={trendRef} className="h-72 w-full" />
        </Card>
        <Card className="p-6">
          <h2 className="text-sm font-bold text-slate-900 mb-2">考勤状态总体分布</h2>
          <div ref={pieRef} className="h-72 w-full" />
        </Card>
      </div>

      {/* Student Rankings & Low Attendance Warnings */}
      <Card className="p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            学生出勤明细与预警清单
            {data?.summary?.warning_count > 0 && (
              <Badge className="bg-rose-100 text-rose-700 border-rose-200">
                <AlertTriangle className="h-3 w-3 mr-1" /> {data.summary.warning_count} 人触发低出勤预警
              </Badge>
            )}
          </h2>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
              <tr>
                <th className="py-3 px-3">学号</th>
                <th className="py-3 px-3">姓名 / 行政班</th>
                <th className="py-3 px-3">教学班</th>
                <th className="py-3 px-3 text-center">总次</th>
                <th className="py-3 px-3 text-center">正常</th>
                <th className="py-3 px-3 text-center">迟到</th>
                <th className="py-3 px-3 text-center">请假</th>
                <th className="py-3 px-3 text-center">缺勤</th>
                <th className="py-3 px-3 w-44">出勤率</th>
                <th className="py-3 px-3 text-center">预警状态</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.student_rankings || []).map((r: any) => (
                <tr key={`${r.student_id}-${r.teaching_class_id}`} className={r.is_warning ? 'bg-rose-50/40' : 'hover:bg-slate-50'}>
                  <td className="py-3 px-3 font-mono">{r.student_no}</td>
                  <td className="py-3 px-3">
                    <div className="font-semibold text-slate-900">{r.student_name}</div>
                    <div className="text-[11px] text-slate-400">{r.admin_class_name}</div>
                  </td>
                  <td className="py-3 px-3 text-slate-600">{r.teaching_class_name}</td>
                  <td className="py-3 px-3 text-center">{r.total_sessions}</td>
                  <td className="py-3 px-3 text-center text-emerald-700 font-medium">{r.present}</td>
                  <td className="py-3 px-3 text-center text-amber-600">{r.late}</td>
                  <td className="py-3 px-3 text-center text-sky-600">{r.excused_leave}</td>
                  <td className="py-3 px-3 text-center text-rose-600 font-bold">{r.absent}</td>
                  <td className="py-3 px-3">
                    <div className="flex items-center gap-2">
                      <div className="flex-1 h-2 bg-slate-200 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full ${r.is_warning ? 'bg-rose-500' : 'bg-emerald-500'}`}
                          style={{ width: `${Math.min(100, r.attendance_rate)}%` }}
                        />
                      </div>
                      <span className="font-mono font-bold w-11 text-right">{r.attendance_rate}%</span>
                    </div>
                  </td>
                  <td className="py-3 px-3 text-center">
                    {r.is_warning ? (
                      <Badge className="bg-rose-100 text-rose-700 border-rose-200">低出勤预警</Badge>
                    ) : (
                      <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200">正常</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
