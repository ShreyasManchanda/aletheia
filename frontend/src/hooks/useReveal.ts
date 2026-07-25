import { useEffect, useRef, useState } from "react";
import type { Paragraph } from "./reveal-types";

const CHUNK_PACE_MS = 45;
const FLUSH_AFTER_MS = 10_000;

type SegmentData = { segment: string };

function makeSegmenter(): ((input: string) => string[]) {
  const IntlAny = Intl as unknown as {
    Segmenter?: new (locale: string, opts: { granularity: string }) => {
      segment(input: string): Iterable<SegmentData>;
    };
  };
  const Seg = IntlAny.Segmenter;
  if (Seg) {
    const seg = new Seg("en", { granularity: "sentence" });
    return (input: string) =>
      [...seg.segment(input)]
        .map((s) => s.segment)
        .filter((s) => s);
  }
  return (input: string) => [input];
}

const segmenter = makeSegmenter();

function buildParagraphs(text: string): Paragraph[] {
  const paras = text.split(/\n\n+/).filter((p) => p.length > 0);
  let pi = 0;
  let ci = 0;
  return paras.map((para) => {
    const segs = segmenter(para);
    const rawChunks = segs.length > 1 ? segs : [para];
    const isFirstPara = pi === 0;
    // First sentence of the first paragraph stays whole (lead) — never split
    // mid-reveal. The rest are sentence-segmented as before.
    const chunks = rawChunks.map((c, idx) => ({
      key: `c${ci++}`,
      text: c,
      lead: isFirstPara && idx === 0,
    }));
    pi++;
    return { key: `p${pi - 1}`, chunks };
  });
}

const prefersReducedMotion =
  typeof window !== "undefined" &&
  "matchMedia" in window &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export interface RevealResult {
  paragraphs: Paragraph[];
  visible: Set<string>;
  complete: boolean;
  edgeKey: string | null;
}

export function useReveal(
  text: string | null,
  opts: { forceReveal?: boolean; enabled?: boolean } = {},
): RevealResult {
  const forceReveal = opts.forceReveal ?? false;
  const enabled = opts.enabled ?? true;
  const paragraphsRef = useRef<Paragraph[]>([]);
  const flatKeysRef = useRef<string[]>([]);
  if (text != null && paragraphsRef.current.length === 0) {
    paragraphsRef.current = buildParagraphs(text);
    flatKeysRef.current = paragraphsRef.current.flatMap((p) => p.chunks.map((c) => c.key));
  }
  const paragraphs = paragraphsRef.current;
  const allKeys = flatKeysRef.current;

  const revealAllNow = forceReveal || !enabled || prefersReducedMotion || allKeys.length === 0;
  const [visible, setVisible] = useState<Set<string>>(
    () => (revealAllNow ? new Set(allKeys) : new Set()),
  );
  const [complete, setComplete] = useState<boolean>(revealAllNow);
  const [edgeKey, setEdgeKey] = useState<string | null>(revealAllNow ? null : null);

  useEffect(() => {
    if (!text || paragraphs.length === 0) {
      paragraphsRef.current = [];
      flatKeysRef.current = [];
      setVisible(new Set());
      setComplete(true);
      setEdgeKey(null);
      return;
    }
    if (revealAllNow) {
      setVisible(new Set(allKeys));
      setComplete(true);
      setEdgeKey(null);
      return;
    }
    setVisible(new Set());
    setComplete(false);
    setEdgeKey(null);
    let idx = 0;
    const start = Date.now();
    let timer: number;
    const tick = () => {
      if (Date.now() - start > FLUSH_AFTER_MS) {
        setVisible(new Set(allKeys));
        setComplete(true);
        setEdgeKey(null);
        return;
      }
      const key = allKeys[idx];
      setVisible((prev) => {
        const next = new Set(prev);
        next.add(key);
        return next;
      });
      setEdgeKey(key);
      idx++;
      if (idx >= allKeys.length) {
        setComplete(true);
        setEdgeKey(null);
        return;
      }
      timer = window.setTimeout(tick, CHUNK_PACE_MS);
    };
    timer = window.setTimeout(tick, CHUNK_PACE_MS);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text, enabled, forceReveal]);

  return { paragraphs, visible, complete, edgeKey };
}