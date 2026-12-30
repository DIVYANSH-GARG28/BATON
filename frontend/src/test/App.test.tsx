import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AuthProvider } from "../app/AuthContext";
import { OfflineSyncProvider } from "../app/OfflineSyncContext";
import { StatusBadge } from "../design-system/StatusBadge";
import { LoginPage } from "../features/auth/LoginPage";
import { HandoversPage } from "../features/handovers/HandoversPage";
import { IncidentsPage } from "../features/incidents/IncidentsPage";
import { InvestigationPage } from "../features/investigation/InvestigationPage";
import { KioskPage } from "../features/kiosk/KioskPage";

function wrap(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <OfflineSyncProvider>
          <MemoryRouter>{ui}</MemoryRouter>
        </OfflineSyncProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe("BATON 2.0 Frontend", () => {
  it("renders StatusBadge with accessible text", () => {
    render(<StatusBadge status="CRITICAL" />);
    expect(screen.getByText("CRITICAL")).toBeInTheDocument();
  });

  it("renders LoginPage with email and password fields", () => {
    render(wrap(<LoginPage />));
    expect(screen.getByText("BATON 2.0")).toBeInTheDocument();
    expect(screen.getByLabelText("Work Email")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });

  it("renders HandoversPage initiation form", () => {
    render(wrap(<HandoversPage />));
    expect(screen.getByText("Handover Workflow")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Initiate Handover" })).toBeInTheDocument();
  });

  it("renders InvestigationPage with AI trigger and Human Approval Gate", () => {
    render(wrap(<InvestigationPage />));
    expect(screen.getByText("Agentic AI Investigation")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Trigger AI Investigation" })).toBeInTheDocument();
    expect(screen.getByText("Human Approval Gate")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve Action" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject Action" })).toBeInTheDocument();
  });

  it("renders IncidentsPage with incident and evidence upload forms", () => {
    render(wrap(<IncidentsPage />));
    expect(screen.getByRole("button", { name: "Report Incident" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upload Evidence" })).toBeInTheDocument();
  });

  it("renders KioskPage with large station actions", () => {
    render(wrap(<KioskPage />));
    expect(screen.getByText("BATON KIOSK")).toBeInTheDocument();
    expect(screen.getByText("Start Battery Handover")).toBeInTheDocument();
    expect(screen.getByText("Station Reconciliation")).toBeInTheDocument();
  });
});
