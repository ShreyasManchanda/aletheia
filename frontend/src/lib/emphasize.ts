// Lightweight client-side emphasis pass: wraps dates, percentages, ticket IDs,
// and PR numbers in <strong> with brand color. No markdown, no names (handled later).
// Returns an array of {text, emphasize} segments for a single line of prose.

export interface Segment {
  text: string;
  emphasize: boolean;
}

// Patterns ordered most-specific first. Ticket IDs like JIRA-123, ENG-4567.
const TICKET = /\b[A-Z][A-Z0-9]+-\d+\b/;
const PR_NUM = /\bPR\s*#\d+\b/i;
const PERCENT = /\b\d+(?:\.\d+)?%/;
// Dates: 2024-01-15, Jan 5, 2024, January 5, 2024, 5 Jan 2024
const DATE_ISO = /\b\d{4}-\d{2}-\d{2}\b/;
const DATE_LONG = /\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b/i;
const DATE_LONG2 = /\b\d{1,2}\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}\b/i;
// Currency / cost figures: $1,200 / £50k / 12,000
const COST = /(?:[$£€]\s?\d[\d,]*(?:\.\d+)?[kKmM]?)|\b\d[\d,]{2,}(?:\.\d+)?[kKmM]?\b/;

const PATTERNS = [TICKET, PR_NUM, PERCENT, DATE_ISO, DATE_LONG, DATE_LONG2, COST];

function firstMatch(text: string): { index: number; length: number } | null {
  let best: { index: number; length: number } | null = null;
  for (const pat of PATTERNS) {
    const m = pat.exec(text);
    if (!m || m.index === undefined || m[0].length === 0) continue;
    if (!best || m.index < best.index) {
      best = { index: m.index, length: m[0].length };
    }
  }
  return best;
}

export function emphasizeLine(line: string): Segment[] {
  const out: Segment[] = [];
  let rest = line;
  let offset = 0;
  while (rest.length > 0) {
    const m = firstMatch(rest);
    if (!m) {
      if (rest.length) out.push({ text: rest, emphasize: false });
      break;
    }
    if (m.index > 0) {
      out.push({ text: rest.slice(0, m.index), emphasize: false });
    }
    out.push({ text: rest.slice(m.index, m.index + m.length), emphasize: true });
    rest = rest.slice(m.index + m.length);
    offset += m.index + m.length;
  }
  return out;
}
