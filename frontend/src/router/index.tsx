import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { LoadingBlock } from "@/components/Feedback";
import { WorkstationLayout } from "@/layouts/WorkstationLayout";
import { LoginPage } from "@/pages/LoginPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { ProtectedRoute } from "@/router/ProtectedRoute";

const DashboardPage = lazy(async () => ({
  default: (await import("@/modules/dashboard/DashboardPage")).DashboardPage,
}));
const DocumentsPage = lazy(async () => ({
  default: (await import("@/modules/documents/DocumentsPage")).DocumentsPage,
}));
const DocumentWorkspacePage = lazy(async () => ({
  default: (await import("@/modules/documents/DocumentWorkspacePage")).DocumentWorkspacePage,
}));
const ReviewsPage = lazy(async () => ({
  default: (await import("@/modules/review/ReviewsPage")).ReviewsPage,
}));
const PatientsPage = lazy(async () => ({
  default: (await import("@/modules/patients/PatientsPage")).PatientsPage,
}));
const SystemPage = lazy(async () => ({
  default: (await import("@/pages/SystemPage")).SystemPage,
}));
const EcgWorkstationPage = lazy(async () => ({
  default: (await import("@/modules/ecg/EcgWorkstationPage")).EcgWorkstationPage,
}));
const TemperatureWorkstationPage = lazy(async () => ({
  default: (await import("@/modules/medical-chart/TemperatureWorkstationPage"))
    .TemperatureWorkstationPage,
}));
const ImagingWorkstationPage = lazy(async () => ({
  default: (await import("@/modules/imaging/ImagingWorkstationPage")).ImagingWorkstationPage,
}));

export function AppRoutes() {
  return (
    <Suspense fallback={<LoadingBlock />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          element={
            <ProtectedRoute>
              <WorkstationLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/documents/:documentId" element={<DocumentWorkspacePage />} />
          <Route path="/reviews" element={<ReviewsPage />} />
          <Route path="/patients" element={<PatientsPage />} />
          <Route path="/ecg" element={<EcgWorkstationPage />} />
          <Route path="/temperature" element={<TemperatureWorkstationPage />} />
          <Route path="/imaging" element={<ImagingWorkstationPage />} />
          <Route path="/system" element={<SystemPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
