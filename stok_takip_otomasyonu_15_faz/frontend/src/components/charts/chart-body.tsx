"use client";

import { type ReactElement, useEffect, useRef, useState } from "react";
import { ResponsiveContainer } from "recharts";

interface ChartBodyProps {
  testId: string;
  className: string;
  children: ReactElement;
}

/** Yeri baştan ayrılır, grafik ekrana yaklaşınca çizilir: yavaş telefon açılışta donmaz. */
export function ChartBody({ testId, className, children }: ChartBodyProps): ReactElement {
  const frame = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);

  useEffect(() => {
    if (near || !frame.current) return;
    const observer = new IntersectionObserver(
      (entries) => entries.some((entry) => entry.isIntersecting) && setNear(true),
      { rootMargin: "100px" },
    );
    observer.observe(frame.current);
    return () => observer.disconnect();
  }, [near]);

  return (
    <div ref={frame} className={className} data-testid={testId}>
      {near && (
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      )}
    </div>
  );
}
