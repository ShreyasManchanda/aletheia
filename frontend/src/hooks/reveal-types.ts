export interface Chunk {
  key: string;
  text: string;
  /** First sentence of the first paragraph — rendered larger, never split. */
  lead?: boolean;
}
export interface Paragraph {
  key: string;
  chunks: Chunk[];
}