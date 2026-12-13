import { useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import { AdminLayout } from "./components/AdminLayout";
import { LoginPage } from "./pages/LoginPage";
import { AnalyticsPage, DashboardPage, ProfilePage, SettingsPage } from "./pages/OverviewPages";
import { ReportDetailPage, ReportsPage } from "./pages/ReportsPage";
import { AIAnalysisPage, OCRAnalysisPage, RuleEnginePage } from "./pages/AnalysisPages";

export default function App() {
  const { user } = useAuth();
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem("rto-theme") === "dark");

  function toggleTheme() {
    setDarkMode((previous) => {
      const next = !previous;
      localStorage.setItem("rto-theme", next ? "dark" : "light");
      return next;
    });
  }

  if (!user) return <LoginPage />;

  return (
    <div className={darkMode ? "app-root theme-dark" : "app-root"}>
      <Routes>
        <Route
          element={
            <AdminLayout
              darkMode={darkMode}
              onToggleTheme={toggleTheme}
            />
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="reports" element={<ReportsPage key="all-reports" />} />
          <Route path="reports/:reportId" element={<ReportDetailPage />} />
          <Route path="review-queue" element={<ReportsPage key="review-queue" reviewQueue />} />
          <Route path="ai-analysis" element={<AIAnalysisPage />} />
          <Route path="ocr-analysis" element={<OCRAnalysisPage />} />
          <Route path="rule-engine" element={<RuleEnginePage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route
            path="settings"
            element={<SettingsPage darkMode={darkMode} onToggleTheme={toggleTheme} />}
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </div>
  );
}
