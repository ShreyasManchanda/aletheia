import { useState, useRef, useEffect, type FormEvent } from "react";
import { ArrowRight } from "@phosphor-icons/react";
import { Spinner } from "./ui/Spinner";
import { cn } from "@/lib/utils";

interface Props {
  onSubmit: (query: string) => void;
  loading: boolean;
  initialValue?: string;
  inputRef?: React.RefObject<HTMLInputElement>;
}

export function ChatInput({ onSubmit, loading, initialValue = "", inputRef }: Props) {
  const [value, setValue] = useState(initialValue);
  const internalRef = useRef<HTMLInputElement>(null);
  const ref = inputRef ?? internalRef;

  useEffect(() => {
    setValue(initialValue);
  }, [initialValue]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const q = value.trim();
    if (!q || loading) return;
    onSubmit(q);
    setValue("");
  };

  return (
    <div className={cn("thinking-border rounded-panel", loading && "active")}>
      <form onSubmit={submit} className="relative w-full">
        <input
          ref={ref}
          type="text"
          name="query"
          inputMode="text"
          autoComplete="off"
          value={value}
          disabled={loading}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Ask Aletheia…"
          aria-label="Query input"
          data-cursor="typing"
          className="chat-input h-14 w-full rounded-panel px-4 pr-12 text-base text-primary outline-none transition-[border-color,box-shadow] duration-150 ease-out disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={loading || !value.trim()}
          aria-label="Submit query"
          className="absolute right-2 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-panel bg-transparent p-0 text-brand transition-[transform,color] duration-150 ease-out hoverFine:bg-surface-2 hoverFine:text-brand-hover active:scale-95 disabled:opacity-50"
          data-cursor="hover"
        >
          {loading ? (
            <Spinner label="Submitting" />
          ) : (
            <ArrowRight size={16} aria-hidden="true" weight="bold" />
          )}
        </button>
      </form>
    </div>
  );
}
