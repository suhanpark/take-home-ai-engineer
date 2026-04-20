"use client";

import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { LoadingQuotes } from "@/components/LoadingQuotes";

interface WarmupStatus {
  ok?: boolean;
  ready?: boolean;
  status?: string;
  phase?: string | null;
  error?: string | null;
}

interface AppBootGateProps {
  children: ReactNode;
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

export function AppBootGate({ children }: AppBootGateProps) {
  const router = useRouter();
  const refreshed = useRef(false);
  const [ready, setReady] = useState(false);
  const [detail, setDetail] = useState<string | null>("Starting backend warmup.");

  useEffect(() => {
    let cancelled = false;

    async function poll() {
      while (!cancelled) {
        try {
          const response = await fetch("/api/healthz", {
            cache: "no-store"
          });

          if (response.ok) {
            const payload = (await response.json()) as WarmupStatus;

            if (cancelled) {
              return;
            }

            setDetail(payload.error ?? payload.phase ?? "Starting backend warmup.");

            if (payload.ready) {
              setReady(true);

              if (!refreshed.current) {
                refreshed.current = true;
                router.refresh();
              }
              return;
            }
          }
        } catch {
          if (!cancelled) {
            setDetail("Waiting for the backend to accept requests.");
          }
        }

        await wait(1200);
      }
    }

    void poll();

    return () => {
      cancelled = true;
    };
  }, [router]);

  return (
    <>
      {children}
      <LoadingQuotes
        active={!ready}
        detail={detail}
        scope="app"
        title="Backend startup"
      />
    </>
  );
}
