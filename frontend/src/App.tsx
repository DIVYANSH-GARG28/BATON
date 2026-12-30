import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./app/AuthContext";
import { OfflineSyncProvider } from "./app/OfflineSyncContext";
import { AppLayout } from "./design-system/AppLayout";
import { LoginPage } from "./features/auth/LoginPage";
import { BatteriesPage } from "./features/batteries/BatteriesPage";
import { BatteryDetailPage } from "./features/batteries/BatteryDetailPage";
import { HandoversPage } from "./features/handovers/HandoversPage";
import { IncidentsPage } from "./features/incidents/IncidentsPage";
import { InvestigationPage } from "./features/investigation/InvestigationPage";
import { KioskPage } from "./features/kiosk/KioskPage";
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
    return <div className="p-6 text-sm text-[#627179]">Loading session...</div>;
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
            <Route
              path="/kiosk"
              element={
                <ProtectedRoute>
                  <KioskPage />
                </ProtectedRoute>
              }
            />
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
