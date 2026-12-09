import React from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { Layout } from '@/components/Layout'
import { LoginPage } from '@/pages/LoginPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { TimetablePage } from '@/pages/TimetablePage'
import { AttendancePage } from '@/pages/AttendancePage'
import { AnalyticsPage } from '@/pages/AnalyticsPage'
import { AcademicsPage } from '@/pages/AcademicsPage'
import { DataCenterPage } from '@/pages/DataCenterPage'
import { AppealsPage } from '@/pages/AppealsPage'
import { MobileCheckinPage } from '@/pages/MobileCheckinPage'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        正在加载智慧课堂考勤系统...
      </div>
    )
  }
  if (!user) {
    const next = encodeURIComponent(location.pathname + location.search)
    return <Navigate to={`/login?next=${next}`} replace />
  }
  return <Layout>{children}</Layout>
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
          <Route path="/timetable" element={<ProtectedRoute><TimetablePage /></ProtectedRoute>} />
          <Route path="/attendance" element={<ProtectedRoute><AttendancePage /></ProtectedRoute>} />
          <Route path="/analytics" element={<ProtectedRoute><AnalyticsPage /></ProtectedRoute>} />
          <Route path="/academics" element={<ProtectedRoute><AcademicsPage /></ProtectedRoute>} />
          <Route path="/data-center" element={<ProtectedRoute><DataCenterPage /></ProtectedRoute>} />
          <Route path="/appeals" element={<ProtectedRoute><AppealsPage /></ProtectedRoute>} />
          <Route path="/m/checkin" element={<ProtectedRoute><MobileCheckinPage /></ProtectedRoute>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
