import { ApiError, apiFetch } from "../api/client";
import { OfflineOperation, updateOperation } from "./offlineQueue";

export const MAX_SYNC_RETRIES = 5;

export async function syncOperation(
  op: OfflineOperation,
  fetcher: typeof apiFetch = apiFetch
): Promise<OfflineOperation> {
  const syncing: OfflineOperation = { ...op, status: "SYNCING", lastError: null };
  await updateOperation(syncing);

  try {
    const res = await fetcher<Record<string, unknown>>(syncing.endpoint, {
      method: syncing.method,
      body: JSON.stringify(syncing.payload),
    });
    const accepted: OfflineOperation = {
      ...syncing,
      status: "ACCEPTED",
      serverResponse: res ?? {},
      lastError: null,
    };
    await updateOperation(accepted);
    return accepted;
  } catch (err) {
    if (err instanceof ApiError) {
      if (err.status === 409) {
        const conflict: OfflineOperation = {
          ...syncing,
          status: "CONFLICT",
          lastError: err.message,
        };
        await updateOperation(conflict);
        return conflict;
      }
      if (err.status >= 400 && err.status < 500) {
        const rejected: OfflineOperation = {
          ...syncing,
          status: "REJECTED",
          lastError: err.message,
        };
        await updateOperation(rejected);
        return rejected;
      }
    }

    const nextRetries = syncing.retryCount + 1;
    const failed: OfflineOperation = {
      ...syncing,
      retryCount: nextRetries,
      status: nextRetries >= MAX_SYNC_RETRIES ? "REJECTED" : "QUEUED",
      lastError: err instanceof Error ? err.message : "Network error during sync",
    };
    await updateOperation(failed);
    return failed;
  }
}

let _batchLock = false;

export async function syncBatch(
  ops: OfflineOperation[],
  fetcher: typeof apiFetch = apiFetch
): Promise<OfflineOperation[]> {
  if (_batchLock) return [];
  _batchLock = true;
  try {
    const byBattery = new Map<string, OfflineOperation[]>();
    for (const op of ops) {
      if (op.status === "QUEUED" || op.status === "SYNCING") {
        const list = byBattery.get(op.batteryId) ?? [];
        list.push(op.status === "SYNCING" ? { ...op, status: "QUEUED" } : op);
        byBattery.set(op.batteryId, list);
      }
    }

    const results: OfflineOperation[] = [];
    for (const batteryOps of byBattery.values()) {
      batteryOps.sort((a, b) => a.clientCreatedAt.localeCompare(b.clientCreatedAt));
      for (const op of batteryOps) {
        const res = await syncOperation(op, fetcher);
        results.push(res);
        if (res.status !== "ACCEPTED") {
          // Block dependent operations for this battery
          break;
        }
      }
    }
    return results;
  } finally {
    _batchLock = false;
  }
}
