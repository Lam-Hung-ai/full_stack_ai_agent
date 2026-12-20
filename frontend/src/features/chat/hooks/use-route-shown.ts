"use client";

import { useEffect, useRef, useState } from "react";

/**
 * False while Next.js keeps this page hidden after navigating away
 * (cacheComponents keeps up to three routes in the DOM inside a hidden
 * <Activity>, which cleans up effects when hidden and runs them again when
 * shown). A hidden page drops its composer so only the visible chat has one.
 *
 * A passive effect, not a layout one: a Suspense boundary showing its
 * fallback again also cleans up layout effects, and that must keep the
 * draft. Hiding is confirmed a tick later, so the effect run twice on mount
 * (React's StrictMode) does not remount the composer and lose what was typed.
 */
export function useRouteShown(): boolean {
  const [shown, setShown] = useState(true);
  const activeRef = useRef(false);
  useEffect(() => {
    activeRef.current = true;
    // Deferred: a synchronous setState inside an effect re-renders in a cascade.
    queueMicrotask(() => setShown(true));
    return () => {
      activeRef.current = false;
      setTimeout(() => {
        if (!activeRef.current) setShown(false);
      });
    };
  }, []);
  return shown;
}
