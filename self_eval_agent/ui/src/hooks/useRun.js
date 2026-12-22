import { useCallback, useEffect, useRef, useState } from "react";
import { clearActiveRun, saveActiveRun } from "../lib/history";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8010";
const POLL_DELAY = 1200;
const MAX_NETWORK_FAILURES = 3;

function wait(ms, signal) {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      window.clearTimeout(timer);
      reject(new DOMException("Polling aborted", "AbortError"));
    }, { once: true });
  });
}

export function useRun() {
  const [status, setStatus] = useState(null);
  const [isRunning, setIsRunning] = useState(false);
  const [isStopping, setIsStopping] = useState(false);
  const controllerRef = useRef(null);
  const runIdRef = useRef(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      controllerRef.current?.abort();
    };
  }, []);

  const poll = useCallback(async (runId) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    runIdRef.current = runId;
    let failures = 0;

    if (mountedRef.current) setIsRunning(true);

    try {
      while (!controller.signal.aborted) {
        try {
          const response = await fetch(`${API_BASE_URL}/api/runs/${runId}`, { signal: controller.signal });
          if (!response.ok) throw new Error("The pipeline status could not be loaded.");
          const nextStatus = await response.json();
          failures = 0;
          if (mountedRef.current) setStatus(nextStatus);

          if (nextStatus.status === "completed") {
            clearActiveRun();
            return { kind: "completed", data: nextStatus };
          }
          if (nextStatus.status === "cancelled") {
            clearActiveRun();
            return { kind: "cancelled", data: nextStatus };
          }
          if (nextStatus.status === "failed") {
            clearActiveRun();
            return { kind: "failed", data: nextStatus };
          }
        } catch (error) {
          if (error.name === "AbortError") throw error;
          failures += 1;
          if (failures >= MAX_NETWORK_FAILURES) throw error;
        }
        await wait(POLL_DELAY, controller.signal);
      }
      throw new DOMException("Polling aborted", "AbortError");
    } finally {
      if (mountedRef.current) {
        setIsRunning(false);
        setIsStopping(false);
      }
      if (runIdRef.current === runId) runIdRef.current = null;
    }
  }, []);

  const start = useCallback(async (query, activeRun) => {
    if (mountedRef.current) {
      setStatus({ status: "running", stage: "Starting", iteration: 0 });
      setIsStopping(false);
    }
    const response = await fetch(`${API_BASE_URL}/api/runs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    if (!response.ok) throw new Error((await response.text()) || "The pipeline request failed.");
    const { run_id: runId } = await response.json();
    saveActiveRun({ ...activeRun, runId });
    return poll(runId);
  }, [poll]);

  const resume = useCallback((runId) => poll(runId), [poll]);

  const cancel = useCallback(async () => {
    const runId = runIdRef.current;
    if (!runId || isStopping) return;
    if (mountedRef.current) setIsStopping(true);
    const response = await fetch(`${API_BASE_URL}/api/runs/${runId}/cancel`, { method: "POST" });
    if (!response.ok) {
      if (mountedRef.current) setIsStopping(false);
      throw new Error((await response.text()) || "The stop request failed.");
    }
    if (mountedRef.current) setStatus((current) => ({ ...current, status: "cancelling", stage: "Stopping" }));
  }, [isStopping]);

  return { status, isRunning, isStopping, start, resume, cancel };
}
