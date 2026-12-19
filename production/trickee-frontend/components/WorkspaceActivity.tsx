"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { fetcher } from "@/lib/api";
import { ROLE_ROUTES } from "@/lib/roles";
import { isAuthSessionEvent, readAuthSessionVersion, readCachedProfile } from "@/lib/auth-storage";

export function WorkspaceActivity({ userId }: { userId: string }) {
  const pathname = usePathname();
  const pending = useRef(Promise.resolve());
  const root = ROLE_ROUTES.find(({ href }) => pathname === href || pathname.startsWith(href + "/"))?.href.slice(1);

  // Send only route templates, never account IDs, query strings or hashes.
  const child = pathname.split("/")[2];
  const section = root === "finance" && child && ["assets", "attention", "costs", "earnings",
    "oems", "recommendations", "reports", "shared", "soc5"].includes(child)
    ? "finance/" + child : root === "vehicle" && child ? "vehicle/detail" : root;

  useEffect(() => {
    // Another tab can change the signed-in user. Discard the previous account's UI.
    function changed(event: StorageEvent) {
      if (isAuthSessionEvent(event)) window.location.reload();
    }
    window.addEventListener("storage", changed);
    return () => window.removeEventListener("storage", changed);
  }, []);

  useEffect(() => {
    if (!section) return;
    let lastInput = Date.now();
    let active = false;
    let disposed = false;
    function send(leaving: boolean) {
      if (readCachedProfile()?.id !== userId) return;
      active = !leaving;
      const version = readAuthSessionVersion();
      const queued = Date.now();
      // Preserve leave/enter ordering across navigation, including two records
      // sharing a privacy-safe route template. Never replay a stale login's queue.
      pending.current = pending.current.catch(() => {}).then(async () => {
        if (readCachedProfile()?.id !== userId || readAuthSessionVersion() !== version || Date.now() - queued > 10000) return;
        const result = await fetcher("/auth/activity", {
          method: "POST", keepalive: true, timeoutMs: 10000,
          body: JSON.stringify({ dashboard: section, leaving }),
        });
        if (!disposed && result.status === 401) window.location.reload();
      }).catch(() => { /* Retry on the next foreground interval. */ });
    }
    function tick() {
      if (document.visibilityState === "visible" && document.hasFocus() && Date.now() - lastInput < 60000) {
        send(false);
      } else if (active) send(true);
    }
    function resume() {
      lastInput = Date.now();
      if (!active) tick();
    }
    function pause() {
      if (active) send(true);
    }
    const inputs = ["pointerdown", "keydown", "scroll", "touchstart", "focus"];
    inputs.forEach(type => window.addEventListener(type, resume, true));
    window.addEventListener("blur", pause);
    window.addEventListener("pagehide", pause);
    document.addEventListener("visibilitychange", tick);
    const timer = window.setInterval(tick, 20000);
    // Only count the committed mount, including under React Strict Mode.
    const initial = window.setTimeout(tick, 0);
    return () => {
      window.clearTimeout(initial);
      disposed = true;
      window.clearInterval(timer);
      inputs.forEach(type => window.removeEventListener(type, resume, true));
      window.removeEventListener("blur", pause);
      window.removeEventListener("pagehide", pause);
      document.removeEventListener("visibilitychange", tick);
      pause();
    };
  }, [section, pathname, userId]);

  return null;
}
