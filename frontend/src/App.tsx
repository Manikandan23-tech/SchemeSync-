
import { Route, Routes, Navigate } from "react-router-dom";

import WelcomePage from "./pages/WelcomePage";
import HomePage from "./pages/HomePage";
import ProfilePage from "./pages/ProfilePage";
import RecommendationsPage from "./pages/RecommendationsPage";
import OpportunitiesPage from "./pages/OpportunitiesPage";
import OpportunityPage from "./pages/OpportunityPage";
import ChatPage from "./pages/ChatPage";
import NotificationCenterPage from "./pages/NotificationCenterPage";
import MyOpportunitiesPage from "./pages/MyOpportunitiesPage";

import AdminLayout from "./pages/admin/AdminLayout";
import AdminSummaryPage from "./pages/admin/AdminSummaryPage";
import SourcesPage from "./pages/admin/SourcesPage";
import DiscoveriesPage from "./pages/admin/DiscoveriesPage";
import ChangesPage from "./pages/admin/ChangesPage";
import AuditLogPage from "./pages/admin/AuditLogPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<WelcomePage />} />

      <Route path="/profile" element={<ProfilePage />} />
      <Route path="/dashboard" element={<HomePage />} />

      <Route path="/recommendations" element={<RecommendationsPage />} />
      <Route path="/opportunities" element={<OpportunitiesPage />} />
      <Route path="/opportunities/:id" element={<OpportunityPage />} />

      <Route path="/tracker" element={<MyOpportunitiesPage />} />
      <Route
        path="/my-opportunities"
        element={<Navigate to="/tracker" replace />}
      />

      <Route path="/chat" element={<ChatPage />} />
      <Route path="/notifications" element={<NotificationCenterPage />} />

      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<AdminSummaryPage />} />
        <Route path="sources" element={<SourcesPage />} />
        <Route path="discoveries" element={<DiscoveriesPage />} />
        <Route path="changes" element={<ChangesPage />} />
        <Route path="audit" element={<AuditLogPage />} />
      </Route>
    </Routes>
  );
}
