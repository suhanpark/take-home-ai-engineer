"use client";

import { useEffect, useState } from "react";

const QUOTES = [
  "Sorting signal from a very claims-shaped pile of paper.",
  "Cross-checking dates, VINs, and anything that refuses to agree.",
  "Reading the packet like an adjuster who distrusts every missing field.",
  "Looking for revised documents before the wrong version wins.",
  "Pulling customer context into the same working memory as the forms.",
  "Turning scattered attachments into a claim story an adjuster can trust.",
  "Flagging contradictions instead of laundering them into false certainty.",
  "Building a first-pass summary before the next question hits chat."
];

interface LoadingQuotesProps {
  active: boolean;
  detail?: string | null;
  scope?: "panel" | "app";
  title?: string;
}

export function LoadingQuotes({
  active,
  detail,
  scope = "panel",
  title = "Cold start cover"
}: LoadingQuotesProps) {
  const [quoteIndex, setQuoteIndex] = useState(0);

  useEffect(() => {
    if (!active) {
      return;
    }

    const timer = window.setInterval(() => {
      setQuoteIndex((current) => (current + 1) % QUOTES.length);
    }, 3000);

    return () => window.clearInterval(timer);
  }, [active]);

  if (!active) {
    return null;
  }

  return (
    <div className={`loading-overlay loading-overlay--${scope}`}>
      <div className="loading-overlay__card">
        <div className="eyebrow">{title}</div>
        <p className="loading-overlay__quote">{QUOTES[quoteIndex]}</p>
        {detail ? <p className="loading-overlay__detail">{detail}</p> : null}
      </div>
    </div>
  );
}
