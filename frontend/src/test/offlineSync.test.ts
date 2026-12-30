import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import * as offlineQueue from "../lib/offlineQueue";
import { MAX_SYNC_RETRIES, syncBatch, syncOperation } from "../lib/syncEngine";

function makeOp(overrides: Partial<offlineQueue.OfflineOperation> = {}): offlineQueue.OfflineOperation {
  return {
    id: "op-1",
    organizationId: "org-1",
    userId: "user-1",
    operationType: "HANDOVER_CREATE",
    batteryId: "bat-1",
    endpoint: "/api/v1/handovers",
    method: "POST",
    payload: { battery_id: "bat-1", idempotency_key: "idem-1" },
    idempotencyKey: "idem-1",
    expectedVersion: 1,
    clientCreatedAt: "2026-12-30T10:00:00Z",
    retryCount: 0,
    lastError: null,
    serverResponse: null,
    status: "QUEUED",
    ...overrides,
  };
}

describe("Offline Sync Engine", () => {
  it("transitions QUEUED -> ACCEPTED on server confirmation", async () => {
    vi.spyOn(offlineQueue, "updateOperation").mockResolvedValue(undefined);
    const fetcher = vi.fn().mockResolvedValue({ id: "h-1", status: "PENDING" });
    const res = await syncOperation(makeOp(), fetcher as never);
    expect(res.status).toBe("ACCEPTED");
    expect(res.serverResponse).toEqual({ id: "h-1", status: "PENDING" });
  });

  it("transitions to CONFLICT on HTTP 409 (stale version / custody changed)", async () => {
    vi.spyOn(offlineQueue, "updateOperation").mockResolvedValue(undefined);
    const fetcher = vi.fn().mockRejectedValue(new ApiError(409, "Stale source custody"));
    const res = await syncOperation(makeOp(), fetcher as never);
    expect(res.status).toBe("CONFLICT");
    expect(res.lastError).toBe("Stale source custody");
  });

  it("transitions to REJECTED on permanent 401/403 without retrying", async () => {
    vi.spyOn(offlineQueue, "updateOperation").mockResolvedValue(undefined);
    const fetcher = vi.fn().mockRejectedValue(new ApiError(403, "Membership revoked"));
    const res = await syncOperation(makeOp(), fetcher as never);
    expect(res.status).toBe("REJECTED");
  });

  it("retries transient network errors up to MAX_SYNC_RETRIES then marks REJECTED", async () => {
    vi.spyOn(offlineQueue, "updateOperation").mockResolvedValue(undefined);
    const fetcher = vi.fn().mockRejectedValue(new Error("Network offline"));
    const r1 = await syncOperation(makeOp({ retryCount: 0 }), fetcher as never);
    expect(r1.status).toBe("QUEUED");
    expect(r1.retryCount).toBe(1);

    const rMax = await syncOperation(makeOp({ retryCount: MAX_SYNC_RETRIES - 1 }), fetcher as never);
    expect(rMax.status).toBe("REJECTED");
    expect(rMax.retryCount).toBe(MAX_SYNC_RETRIES);
  });

  it("enforces per-battery ordering, blocks dependent ops on failure, and recovers SYNCING", async () => {
    vi.spyOn(offlineQueue, "updateOperation").mockResolvedValue(undefined);
    const fetcher = vi.fn().mockImplementation(async (endpoint: string) => {
      if (endpoint === "/fail") throw new ApiError(409, "Conflict");
      return { ok: true };
    });

    const ops = [
      makeOp({ id: "b1-1", batteryId: "bat-1", endpoint: "/fail", clientCreatedAt: "2026-12-30T10:00:00Z" }),
      makeOp({ id: "b1-2", batteryId: "bat-1", endpoint: "/ok", clientCreatedAt: "2026-12-30T10:01:00Z" }),
      makeOp({ id: "b2-1", batteryId: "bat-2", endpoint: "/ok", status: "SYNCING", clientCreatedAt: "2026-12-30T10:00:00Z" }),
    ];

    const results = await syncBatch(ops, fetcher as never);
    // b1-1 fails -> b1-2 is blocked; b2-1 (recovered from SYNCING) succeeds
    expect(results.map((r) => [r.id, r.status])).toEqual([
      ["b1-1", "CONFLICT"],
      ["b2-1", "ACCEPTED"],
    ]);
  });
});
