import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

export interface ToastState {
  id: number;
  message: string;
}

let counter = 0;
const listeners = new Set<(t: ToastState) => void>();

export function toast(message: string): void {
  const t = { id: ++counter, message };
  listeners.forEach((l) => l(t));
}

export function ToastHost() {
  const [items, setItems] = useState<ToastState[]>([]);
  useEffect(() => {
    const handler = (t: ToastState) => {
      setItems((prev) => [...prev, t]);
      window.setTimeout(() => setItems((prev) => prev.filter((x) => x.id !== t.id)), 4000);
    };
    listeners.add(handler);
    return () => {
      listeners.delete(handler);
    };
  }, []);
  if (items.length === 0) return null;
  return createPortal(
    <div className="fixed bottom-6 right-6 z-toast flex flex-col gap-2" role="region" aria-label="Notifications">
      {items.map((t) => (
        <div
          key={t.id}
          className="fade-in rounded-panel border border-border bg-surface px-4 py-3 text-sm text-primary shadow-md"
          role="status"
        >
          {t.message}
        </div>
      ))}
    </div>,
    document.body,
  );
}