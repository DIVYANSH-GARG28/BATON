export type OfflineOpStatus = "QUEUED" | "SYNCING" | "ACCEPTED" | "REJECTED" | "CONFLICT";

export interface OfflineOperation {
  id: string;
  organizationId: string;
  userId: string;
  operationType: "HANDOVER_CREATE" | "HANDOVER_ACK";
  batteryId: string;
  endpoint: string;
  method: "POST";
  payload: Record<string, unknown>;
  idempotencyKey: string;
  expectedVersion: number | null;
  clientCreatedAt: string;
  retryCount: number;
  lastError: string | null;
  serverResponse: Record<string, unknown> | null;
  status: OfflineOpStatus;
}

const DB_NAME = "baton_offline_db";
const DB_VERSION = 1;
const STORE_NAME = "operations";

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("IndexedDB is unavailable in this environment"));
      return;
    }
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "id" });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error ?? new Error("Failed to open IndexedDB"));
  });
}

export async function enqueueOperation(op: OfflineOperation): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).put(op);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error ?? new Error("Failed to enqueue operation"));
  });
}

export async function listOperationsForActor(
  organizationId: string,
  userId: string
): Promise<OfflineOperation[]> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const req = tx.objectStore(STORE_NAME).getAll();
    req.onsuccess = () => {
      const all = (req.result as OfflineOperation[]) ?? [];
      const filtered = all
        .filter((o) => o.organizationId === organizationId && o.userId === userId)
        .sort((a, b) => a.clientCreatedAt.localeCompare(b.clientCreatedAt));
      resolve(filtered);
    };
    req.onerror = () => reject(req.error ?? new Error("Failed to read offline queue"));
  });
}

export async function updateOperation(op: OfflineOperation): Promise<void> {
  return enqueueOperation(op);
}

export async function removeOperation(id: string): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).delete(id);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error ?? new Error("Failed to remove operation"));
  });
}
