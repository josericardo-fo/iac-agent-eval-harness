import type { SceneData } from "./types";

export type Block = { start: number; end: number }; // índices 0-based, inclusivos

const HEADER = /^resource\s+"([^"]+)"\s+"([^"]+)"/;

// Id `<tipo>.<nome>` do recurso declarado na linha, ou null.
export const headerId = (line: string): string | null => {
  const m = HEADER.exec(line);
  return m ? `${m[1]}.${m[2]}` : null;
};

// Do cabeçalho em `start` até o `}` na coluna 0.
export const blockFrom = (lines: string[], start: number): Block => {
  let end = start;
  while (end < lines.length - 1 && !/^\}/.test(lines[end])) end++;
  return { start, end };
};

// Intervalo do bloco `resource "<type>" "<name>" {` do nó `id`.
export const findBlock = (lines: string[], id: string): Block | null => {
  const start = lines.findIndex((l) => headerId(l) === id);
  return start < 0 ? null : blockFrom(lines, start);
};

// Todos os cabeçalhos de recurso (linha 0-based + id).
export const headerLines = (lines: string[]): { id: string; line: number }[] =>
  lines.flatMap((l, line) => {
    const id = headerId(l);
    return id ? [{ id, line }] : [];
  });

// Write "completo": primeira versão do arquivo ou quase todas as linhas não vazias mudaram.
export const isFullWrite = (data: SceneData, i: number): boolean => {
  const s = data.steps[i];
  if (s.kind !== "write" || s.code === undefined) return false;
  const file = s.file ?? data.code?.file;
  const hadBefore = data.steps
    .slice(0, i)
    .some((p) => p.kind === "write" && p.code !== undefined && (p.file ?? data.code?.file) === file);
  if (!hadBefore) return true;
  const nonEmpty = s.code.split("\n").filter((l) => l.trim()).length;
  return (s.changed?.length ?? 0) >= 0.9 * nonEmpty;
};

// Um "beat" de revelação: um ou mais blocos de topo; `id` só em um bloco `resource` sozinho.
export type Beat = Block & { id: string | null };

// Blocos de topo: o cabeçalho fica na coluna 0 e o bloco termina no `}` da coluna 0.
// Linhas em branco anteriores grudam no bloco seguinte; o resto final, no último bloco.
const topBlocks = (lines: string[]): Beat[] => {
  const blocks: Beat[] = [];
  let start = 0;
  let header: number | null = null;
  lines.forEach((l, i) => {
    if (header === null && /^[A-Za-z_]/.test(l)) header = i;
    if (header === null) return;
    const closes = i === header ? /\}\s*$/.test(l) : l.startsWith("}");
    if (closes) {
      blocks.push({ start, end: i, id: headerId(lines[header]) });
      start = i + 1;
      header = null;
    }
  });
  if (blocks.length && start < lines.length) blocks[blocks.length - 1].end = lines.length - 1;
  return blocks;
};

// Beats do arquivo: os blocos antes do primeiro `resource` se agrupam (até `maxPre` linhas por
// beat); depois vem um beat por bloco.
export const revealBeats = (lines: string[], maxPre: number): Beat[] => {
  const blocks = topBlocks(lines);
  const first = blocks.findIndex((b) => b.id !== null);
  if (first < 0) return blocks.length ? [{ start: 0, end: lines.length - 1, id: null }] : [];
  const pre: Beat[] = [];
  for (const b of blocks.slice(0, first)) {
    const last = pre[pre.length - 1];
    if (last && b.end - last.start + 1 <= maxPre) last.end = b.end;
    else pre.push({ ...b });
  }
  return [...pre, ...blocks.slice(first)];
};
