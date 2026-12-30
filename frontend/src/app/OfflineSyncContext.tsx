import { useQueryClient } from "@tanstack/react-query";
import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { listOperationsForActor, OfflineOperation } from "../lib/offlineQueue";
import { syncBatch } from "../lib/syncEngine";
import { useAuth } from "./AuthContext";

interface OfflineSyncState {
  isOnline: boolean;
  operations: OfflineOperation[];
  lastSyncedAt: string | null;
  syncing: boolean;
  refreshQueue: () => Promise<void>;
  syncNow: () => Promise<void>;
}

const OfflineSyncContext = createContext<OfflineSyncState | undefined>(undefined);

export function OfflineSyncProvider({ children }: { children: React.ReactNode }) {
  const { user, organizationId } = useAuth();
  const qc = useQueryClient();
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  const [operations, setOperations] = useState<OfflineOperation[]>([]);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const [syncing, setSyncing] = useState<boolean>(false);

  const refreshQueue = useCallback(async () => {
    if (!user || !organizationId) {
      setOperations([]);
      return;
    }
    try {
      const ops = await listOperationsForActor(organizationId, user.id);
      setOperations(ops);
    } catch {
      setOperations([]);
    }
  }, [user, organizationId]);

  const syncNow = useCallback(async () => {
    if (!user || !organizationId || !isOnline || syncing) return;
    setSyncing(true);
    try {
      const ops = await listOperationsForActor(organizationId, user.id);
      await syncBatch(ops);
      setLastSyncedAt(new Date().toISOString());
      await refreshQueue();
      qc.invalidateQueries({ queryKey: ["batteries", organizationId] });
    } finally {
      setSyncing(false);
    }
  }, [user, organizationId, isOnline, syncing, refreshQueue, qc]);

  useEffect(() => {
    refreshQueue();
  }, [refreshQueue]);

  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      void syncNow();
    };
    const onOffline = () => setIsOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [syncNow]);

  return (
    <OfflineSyncContext.Provider
      value={{ isOnline, operations, lastSyncedAt, syncing, refreshQueue, syncNow }}
    >
      {children}
    </OfflineSyncContext.Provider>
  );
}

export function useOfflineSync() {
  const ctx = useContext(OfflineSyncContext);
  if (!ctx) throw new Error("useOfflineSync must be used inside OfflineSyncProvider");
  return ctx;
}
