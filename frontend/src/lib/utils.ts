import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function getDeviceFingerprint(): string {
  const key = 'smart_attendance_device_fp'
  let fp = localStorage.getItem(key)
  if (!fp) {
    fp = 'web-' + Math.random().toString(36).slice(2, 12) + '-' + Date.now().toString(36)
    localStorage.setItem(key, fp)
  }
  return fp
}

export const STATUS_BADGE: Record<string, { label: string; color: string }> = {
  present: { label: '正常出勤', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  late: { label: '迟到', color: 'bg-amber-50 text-amber-700 border-amber-200' },
  excused_leave: { label: '请假', color: 'bg-sky-50 text-sky-700 border-sky-200' },
  absent: { label: '缺勤', color: 'bg-rose-50 text-rose-700 border-rose-200' },
  early_leave: { label: '早退', color: 'bg-orange-50 text-orange-700 border-orange-200' },
  pending: { label: '未签到', color: 'bg-slate-100 text-slate-600 border-slate-200' },
}

export const WEEKDAYS = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日']
