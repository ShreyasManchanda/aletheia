import type { SourceCitation } from "../types/api";
import { CitationCard } from "./CitationCard";
import { Eyebrow } from "./Eyebrow";

interface Props {
  sources: SourceCitation[];
  onSelect: (chunkId: string) => void;
  selectedChunkId: string | null;
  hoveredChunkId?: string | null;
}

export function CitationStrip({ sources, onSelect, selectedChunkId, hoveredChunkId }: Props) {
  if (sources.length === 0) return null;
  return (
    <section aria-label="Sources" className="w-full">
      <Eyebrow>Sources</Eyebrow>
      <div className="scroll-area flex gap-3 overflow-x-auto pb-1" role="list">
        {sources.map((s) => (
          <div key={s.chunk_id} role="listitem" className="flex-shrink-0">
            <CitationCard
              src={s}
              onSelect={onSelect}
              selected={selectedChunkId === s.chunk_id}
              hovered={hoveredChunkId === s.chunk_id}
            />
          </div>
        ))}
      </div>
    </section>
  );
}