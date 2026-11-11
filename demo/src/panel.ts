import { CODE_CARD, LH, VIEW_TOP, VIS } from "./layout";
import { findBlock, isFullWrite } from "./hcl";
import { sampleTrack, lerpTo, type Key } from "./track";
import { BEAT_FRAMES, beatFrame, stepIndexAt, type Timeline } from "./timeline";
import type { SceneData, StepKind } from "./types";

// Geometria e estado (puros) do painel esquerdo: terminal + código. A `CodePanel` só desenha;
// a `Spark` usa as mesmas funções para achar onde o agente está atuando.

export const VIEW_H = VIS * LH;
export const DIM = 0.6; // opacidade do código fora do foco
export const SCROLL_FRAMES = 8;

const CMD_H = 32;
const LINE_H = 28;
const ENTRY_GAP = 18;
const TERM_PAD = 14;

// ---------- abas ----------

export type Tab = "terminal" | "code";
const CODE_KINDS: StepKind[] = ["write", "plan", "apply"];

export const tabOfStep = (data: SceneData, i: number): Tab =>
  data.code && CODE_KINDS.includes(data.steps[i].kind) ? "code" : "terminal";

// Aba ativa no frame e o frame em que a sequência atual nela começou.
export const tabAt = (data: SceneData, tl: Timeline, frame: number) => {
  const idx = stepIndexAt(tl, frame);
  const tab = tabOfStep(data, idx);
  let from = idx;
  while (from > 0 && tabOfStep(data, from - 1) === tab) from--;
  return { tab, since: tl.starts[from], idx };
};

// ---------- terminal ----------

export type TermEntry = { head: string; lines: string[]; y: number; h: number };

// Um registro por passo: `$ comando` + resumo (ou a legenda, se não houver resumo).
const GENERIC = new Set(["lê os arquivos", "escreve o Terraform"]);

export const termLayout = (data: SceneData): TermEntry[] => {
  let y = TERM_PAD;
  return data.steps.map((s) => {
    // legenda genérica repete o comando ("read x.tf" / "lê os arquivos"); as específicas ficam
    const redundant = !s.command || GENERIC.has(s.caption);
    const lines = s.summary?.length ? s.summary : redundant ? [] : [s.caption];
    const entry = {
      head: s.command ?? s.caption,
      lines,
      y,
      h: CMD_H + lines.length * LINE_H + ENTRY_GAP,
    };
    y += entry.h;
    return entry;
  });
};

export const termScroll = (data: SceneData, tl: Timeline, frame: number): number => {
  const es = termLayout(data);
  const keys: Key<number>[] = es.map((e, i) => ({
    f: tl.starts[i],
    dur: 10,
    v: Math.max(0, e.y + e.h - ENTRY_GAP - VIEW_H + TERM_PAD),
  }));
  return sampleTrack(keys, frame, 0);
};

// Centro (coordenada de tela) da linha de comando do registro `i`.
export const termAnchor = (data: SceneData, tl: Timeline, i: number, frame: number) => {
  const e = termLayout(data)[i];
  const y = VIEW_TOP + e.y - termScroll(data, tl, frame) + CMD_H / 2;
  return { x: CODE_CARD.x + 28, y: Math.min(VIEW_TOP + VIEW_H - 16, Math.max(VIEW_TOP + 16, y)) };
};

// ---------- código ----------

export type CodeView = {
  file: string;
  lines: string[];
  shown: number;
  scroll: number; // em linhas
  marks: Set<number>; // linhas em foco; as demais ficam esmaecidas
  tone: "write" | "apply";
  fresh: { start: number; end: number; since: number } | null; // bloco recém-revelado
  cursor: number; // linha (fracionária) onde o agente está escrevendo
};

const EMPTY = (file: string): CodeView => ({
  file,
  lines: [],
  shown: 0,
  scroll: 0,
  marks: new Set(),
  tone: "write",
  fresh: null,
  cursor: 0,
});

const maxScroll = (total: number) => Math.max(0, total - VIS);
// o fim do bloco novo fica perto da base da janela (como num editor)
const bottomScroll = (end: number, total: number) =>
  Math.min(maxScroll(total), Math.max(0, end + 2 - VIS));
const editTarget = (changed: number[], total: number) =>
  Math.min(maxScroll(total), Math.max(0, (changed[0] ?? 1) - 1 - 6));

const scrollAtEnd = (data: SceneData, tl: Timeline, i: number): number => {
  const lines = (data.steps[i].code ?? "").split("\n");
  const bs = tl.beats[i];
  return bs
    ? bottomScroll(bs[bs.length - 1].end, lines.length)
    : editTarget(data.steps[i].changed ?? [], lines.length);
};

export const computeView = (data: SceneData, tl: Timeline, frame: number): CodeView => {
  const steps = data.steps;
  const fileName = data.code?.file ?? "main.tf";
  let w = -1;
  let prevW = -1;
  steps.forEach((s, i) => {
    if (s.kind === "write" && s.code !== undefined && frame >= tl.starts[i]) {
      prevW = w;
      w = i;
    }
  });
  if (w < 0) return EMPTY(fileName);
  const s = steps[w];
  const lines = (s.code ?? "").split("\n");
  const file = s.file ?? fileName;
  const end = tl.starts[w] + tl.durations[w];
  const base = { file, lines };

  // apply: o código acompanha o nó que acaba de acender
  if (tl.applyIndex >= 0 && w < tl.applyIndex && frame >= tl.applyStart && data.nodes.length) {
    const keys: Key<number>[] = [];
    const blocks = tl.applyOrder.map((id) => findBlock(lines, id));
    tl.applyOrder.forEach((id, k) => {
      const b = blocks[k];
      if (b) {
        keys.push({ f: tl.litFrame[id] - SCROLL_FRAMES, dur: SCROLL_FRAMES, v: Math.min(maxScroll(lines.length), Math.max(0, b.start - 2)) });
      }
    });
    let cur = -1;
    tl.applyOrder.forEach((id, k) => {
      if (frame >= tl.litFrame[id] - 4) cur = k;
    });
    const applyEnd = tl.starts[tl.applyIndex] + tl.durations[tl.applyIndex];
    const marks = new Set<number>();
    const b = cur >= 0 ? blocks[cur] : null;
    if (b && frame < applyEnd) for (let l = b.start; l <= b.end; l++) marks.add(l);
    return {
      ...base,
      shown: lines.length,
      scroll: sampleTrack(keys, frame, scrollAtEnd(data, tl, w)),
      marks,
      tone: "apply",
      fresh: null,
      cursor: b?.end ?? 0,
    };
  }

  const bs = tl.beats[w];
  if (bs && isFullWrite(data, w)) {
    const total = lines.length;
    let n = 0;
    bs.forEach((_, k) => {
      if (frame >= beatFrame(tl, w, k)) n = k + 1;
    });
    const scrollKeys = bs.map((b, k) => ({ f: beatFrame(tl, w, k), dur: SCROLL_FRAMES, v: bottomScroll(b.end, total) }));
    const cursorKeys = bs.map((b, k) => ({ f: beatFrame(tl, w, k), dur: SCROLL_FRAMES, v: b.end }));
    const cur = n > 0 ? bs[n - 1] : null;
    const live = frame < end - 6;
    const marks = new Set<number>();
    if (cur && live) for (let l = cur.start; l <= cur.end; l++) marks.add(l);
    return {
      ...base,
      shown: cur ? cur.end + 1 : 0,
      scroll: sampleTrack(scrollKeys, frame, 0),
      marks,
      tone: "write",
      fresh: cur ? { start: cur.start, end: cur.end, since: beatFrame(tl, w, n - 1) } : null,
      cursor: sampleTrack(cursorKeys, frame, bs[0]?.start ?? 0),
    };
  }

  // edição parcial: rola até a mudança e destaca as linhas alteradas
  const changed = s.changed ?? [];
  const target = editTarget(changed, lines.length);
  const from = prevW >= 0 ? scrollAtEnd(data, tl, prevW) : 0;
  return {
    ...base,
    shown: lines.length,
    scroll: lerpTo(from, target, frame, tl.starts[w] + 6, 26),
    marks: new Set(changed.map((c) => c - 1)),
    tone: "write",
    fresh: null,
    cursor: (changed[0] ?? 1) - 1,
  };
};

// Y de tela do centro da linha `line` (fracionária), limitado à janela.
export const lineY = (line: number, scroll: number) =>
  Math.min(VIEW_TOP + VIEW_H - LH / 2, Math.max(VIEW_TOP + LH / 2, VIEW_TOP + (line - scroll + 0.5) * LH));

export const BEAT_FADE = Math.min(6, BEAT_FRAMES);
