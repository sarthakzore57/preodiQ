import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './components/Toast';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import AcademicStructurePage from './pages/AcademicStructurePage';
import SubjectsPage from './pages/SubjectsPage';
import TeachersPage from './pages/TeachersPage';
import AllocationsPage from './pages/AllocationsPage';
import ClassroomsPage from './pages/ClassroomsPage';
import LaboratoriesPage from './pages/LaboratoriesPage';
import BatchesPage from './pages/BatchesPage';
import ShiftsPage from './pages/ShiftsPage';
import ElectivesPage from './pages/ElectivesPage';
import ConfigWizardPage from './pages/ConfigWizardPage';
import GeneratePage from './pages/GeneratePage';
import TimetableViewerPage from './pages/TimetableViewerPage';
import ConflictReportsPage from './pages/ConflictReportsPage';
import AnalyticsPage from './pages/AnalyticsPage';
import SettingsPage from './pages/SettingsPage';

function ProtectedRoute({ children }) {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="academic-structure" element={<AcademicStructurePage />} />
        <Route path="subjects" element={<SubjectsPage />} />
        <Route path="teachers" element={<TeachersPage />} />
        <Route path="allocations" element={<AllocationsPage />} />
        <Route path="classrooms" element={<ClassroomsPage />} />
        <Route path="laboratories" element={<LaboratoriesPage />} />
        <Route path="batches" element={<BatchesPage />} />
        <Route path="shifts" element={<ShiftsPage />} />
        <Route path="electives" element={<ElectivesPage />} />
        <Route path="configuration" element={<ConfigWizardPage />} />
        <Route path="generate" element={<GeneratePage />} />
        <Route path="viewer" element={<TimetableViewerPage />} />
        <Route path="conflicts" element={<ConflictReportsPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
