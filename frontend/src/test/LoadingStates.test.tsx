import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client";
import { AuthProvider } from "../app/AuthContext";
import { OfflineSyncProvider } from "../app/OfflineSyncContext";
import { IncidentsPage } from "../features/incidents/IncidentsPage";
import { InvestigationPage } from "../features/investigation/InvestigationPage";
import { ReconciliationPage } from "../features/reconciliation/ReconciliationPage";

function wrap(ui: React.ReactNode) {
  const qc = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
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

function deferred<T>() {
  let resolve!: (val: T) => void;
  let reject!: (err: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("Button-level Loading States", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("InvestigationPage Run Gap Detection enters loading, disables duplicate clicks, and clears on success and failure", async () => {
    let callCount = 0;
    const d1 = deferred<{ detected_count: number }>();

    vi.spyOn(client, "apiFetch").mockImplementation((path: string) => {
      if (path.includes("/gaps/detect")) {
        callCount += 1;
        return d1.promise;
      }
      return Promise.resolve([]);
    });

    render(wrap(<InvestigationPage />));
    const btn = screen.getByRole("button", { name: "Run Gap Detection" });
    expect(btn).not.toBeDisabled();

    fireEvent.click(btn);
    await waitFor(() => {
      expect(screen.getByText("Detecting...")).toBeInTheDocument();
    });
    expect(btn).toBeDisabled();

    // Duplicate click while pending should not trigger another request
    fireEvent.click(btn);
    expect(callCount).toBe(1);

    d1.resolve({ detected_count: 0 });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Run Gap Detection" })).not.toBeDisabled();
    });

    // Test failure clears loading state
    const d2 = deferred<{ detected_count: number }>();
    vi.spyOn(client, "apiFetch").mockImplementation((path: string) => {
      if (path.includes("/gaps/detect")) {
        return d2.promise;
      }
      return Promise.resolve([]);
    });

    fireEvent.click(screen.getByRole("button", { name: "Run Gap Detection" }));
    await waitFor(() => {
      expect(screen.getByText("Detecting...")).toBeInTheDocument();
    });
    d2.reject(new Error("Server error"));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Run Gap Detection" })).not.toBeDisabled();
    });
  });

  it("IncidentsPage Upload Evidence enters loading, disables duplicate clicks, and clears on success", async () => {
    let uploadCalls = 0;
    const d = deferred<{ id: string; file_name: string; checksum_sha256: string }>();

    vi.spyOn(client, "apiFetch").mockImplementation((path: string) => {
      if (path.includes("/evidence")) {
        uploadCalls += 1;
        return d.promise;
      }
      return Promise.resolve([]);
    });

    render(wrap(<IncidentsPage />));
    fireEvent.change(screen.getByLabelText("Evidence File Name"), { target: { value: "note.txt" } });
    fireEvent.change(screen.getByLabelText("Evidence Content"), { target: { value: "Observed dent" } });

    const btn = screen.getByRole("button", { name: "Upload Evidence" });
    fireEvent.click(btn);

    await waitFor(() => {
      expect(screen.getByText("Uploading...")).toBeInTheDocument();
    });
    expect(btn).toBeDisabled();

    fireEvent.click(btn);
    expect(uploadCalls).toBe(1);

    d.resolve({ id: "ev-1", file_name: "note.txt", checksum_sha256: "abcdef1234567890" });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Upload Evidence" })).not.toBeDisabled();
    });
  });

  it("ReconciliationPage Submit Observation enters loading, disables duplicate clicks, and clears on failure", async () => {
    let submitCalls = 0;
    const d = deferred<unknown>();

    vi.spyOn(client, "apiFetch").mockImplementation((path: string) => {
      if (path.includes("/stations")) {
        return Promise.resolve([{ id: "st-1", name: "Station Alpha", code: "ST-A", city: "BLR" }]);
      }
      if (path.includes("/batteries")) {
        return Promise.resolve([{ id: "bat-1", serial_number: "BAT-001", qr_code: "QR-001" }]);
      }
      if (path.includes("/reconciliations")) {
        submitCalls += 1;
        return d.promise;
      }
      return Promise.resolve([]);
    });

    render(wrap(<ReconciliationPage />));
    const btn = screen.getByRole("button", { name: "Submit Observation" });
    fireEvent.submit(btn.closest("form")!);

    await waitFor(() => {
      expect(screen.getByText("Submitting...")).toBeInTheDocument();
    });
    expect(btn).toBeDisabled();

    fireEvent.click(btn);
    expect(submitCalls).toBe(1);

    d.reject(new Error("Network error"));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Submit Observation" })).not.toBeDisabled();
    });
  });
});
