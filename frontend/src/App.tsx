import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./app/AuthContext";
import { OfflineSyncProvider } from "./app/OfflineSyncContext";
import { AppLayout } from "./design-system/AppLayout";
import { FullPageLoader } from "./design-system/Loaders";
import { LoginPage } from "./features/auth/LoginPage";
import { DemoArchitecturePage } from "./features/demo/DemoArchitecturePage";
import { DemoEntryPage } from "./features/demo/DemoEntryPage";
import { DemoStoryPage } from "./features/demo/DemoStoryPage";
import { DemoWalkthroughPage } from "./features/demo/DemoWalkthroughPage";
import { BatteriesPage } from "./features/batteries/BatteriesPage";
import { BatteryDetailPage } from "./features/batteries/BatteryDetailPage";
import { HandoversPage } from "./features/handovers/HandoversPage";
import { IncidentsPage } from "./features/incidents/IncidentsPage";
import { InvestigationPage } from "./features/investigation/InvestigationPage";
import { KioskLayout, KioskPage } from "./features/kiosk/KioskPage";
import { OverviewPage } from "./features/overview/OverviewPage";
import { ReconciliationPage } from "./features/reconciliation/ReconciliationPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { WalkthroughPage } from "./features/walkthrough/WalkthroughPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return <FullPageLoader label="Restoring session..." />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <OfflineSyncProvider>
          <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/demo" element={<DemoEntryPage />} />
            <Route path="/demo/walkthrough" element={<DemoWalkthroughPage />} />
            <Route path="/demo/architecture" element={<DemoArchitecturePage />} />
            <Route
              path="/demo/story"
              element={
                <ProtectedRoute>
                  <DemoStoryPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/kiosk"
              element={
                <ProtectedRoute>
                  <KioskLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<KioskPage />} />
              <Route path="handover" element={<HandoversPage />} />
              <Route path="reconciliation" element={<ReconciliationPage />} />
            </Route>
            <Route
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route path="/overview" element={<OverviewPage />} />
              <Route path="/batteries" element={<BatteriesPage />} />
              <Route path="/batteries/:id" element={<BatteryDetailPage />} />
              <Route path="/handovers" element={<HandoversPage />} />
              <Route path="/incidents" element={<IncidentsPage />} />
              <Route path="/reconciliation" element={<ReconciliationPage />} />
              <Route path="/investigation" element={<InvestigationPage />} />
              <Route path="/walkthrough" element={<WalkthroughPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/overview" replace />} />
          </Routes>
        </BrowserRouter>
        </OfflineSyncProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
