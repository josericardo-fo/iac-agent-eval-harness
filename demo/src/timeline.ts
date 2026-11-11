import { isFullWrite, revealBeats, type Beat } from "./hcl";
import type { SceneData } from "./types";

export const FPS = 30;
export const STEP_FRAMES = 2 * FPS;
export const ERROR_FRAMES = Math.round(2.5 * FPS);
export const CARD_FRAMES = 6 * FPS;
export const INTRO_FRAMES = Math.round(3.5 * FPS);
// Write completo: um bloco do arquivo por "beat" (frames relativos ao início do passo)
export const BEAT_START = 0; // o primeiro bloco entra junto com o passo
export const BEAT_FRAMES = 12;
export const BEAT_TAIL = 26;
export const PRE_MAX_LINES = 20; // linhas por beat nos blocos antes do primeiro resource
export const CLICK_AT = 8; // a faísca "clica" no nó do bloco este tanto depois que ele aparece
// Apply: a faísca visita um nó por vez; o nó acende quando ela chega
export const APPLY_LEAD = 18;
export const LIT_STEP = 10;
export const APPLY_TAIL = 30;
// Verify: visita os nós já acesos, espalhada pelos passos verify
export const VISIT_LEAD = 18;
export const VISIT_STEP = 8;
export const VISIT_TAIL = 14;

export type Timeline = {
  intro: number;
  starts: number[];
  durations: number[];
  stepsEnd: number;
  total: number;
  applyIndex: number;
  applyStart: number;
  // nós na ordem do apply (onda, depois grupo) e frame absoluto em que cada um acende
  applyOrder: string[];
  litFrame: Record<string, number>;
  // frame absoluto em que o nó vira "planejado" (a faísca clica nele)
  plannedFrame: Record<string, number>;
  // cliques da faísca em nós, por passo write
  clicks: { id: string; f: number }[][];
  // beats de cada passo write completo (null nos demais)
  beats: (Beat[] | null)[];
  // nós visitados por passo verify e frame absoluto de cada conferência
  visits: string[][];
  checkFrame: Record<string, number>;
};

const GROUP_ORDER = ["rede", "dados", "computacao", "identidade", "outros"];

export const beatFrame = (tl: Timeline, i: number, b: number) =>
  tl.starts[i] + BEAT_START + b * BEAT_FRAMES;

// Índice do passo ativo no frame absoluto.
export const stepIndexAt = (tl: Timeline, frame: number) => {
  let idx = 0;
  for (let i = 0; i < tl.starts.length; i++) if (frame >= tl.starts[i]) idx = i;
  return idx;
};

export const computeTimeline = (data: SceneData): Timeline => {
  const steps = data.steps;
  const applyIndex = steps.findIndex((s) => s.kind === "apply");
  const verifyIdx = steps.flatMap((s, i) => (s.kind === "verify" ? [i] : []));
  const n = data.nodes.length;
  const perVerify = verifyIdx.length ? Math.ceil(n / verifyIdx.length) : 0;
  const beats = steps.map((s, i) =>
    isFullWrite(data, i) ? revealBeats((s.code ?? "").split("\n"), PRE_MAX_LINES) : null,
  );

  const durations = steps.map((s, i) => {
    if (s.kind === "apply" && n > 0)
      return Math.max(STEP_FRAMES, APPLY_LEAD + n * LIT_STEP + APPLY_TAIL);
    if (s.kind === "verify" && n > 0)
      return Math.max(STEP_FRAMES, VISIT_LEAD + perVerify * VISIT_STEP + VISIT_TAIL);
    if (s.kind === "error") return ERROR_FRAMES;
    const b = beats[i];
    return b ? BEAT_START + b.length * BEAT_FRAMES + BEAT_TAIL : STEP_FRAMES;
  });
  const intro = data.prompt ? INTRO_FRAMES : 0;
  const starts: number[] = [];
  let acc = intro;
  for (const d of durations) {
    starts.push(acc);
    acc += d;
  }
  const applyStart = applyIndex >= 0 ? starts[applyIndex] : acc;

  // ordem do apply: onda topológica, depois grupo e id
  const applyOrder = [...data.nodes]
    .sort(
      (a, b) =>
        a.wave - b.wave ||
        GROUP_ORDER.indexOf(a.group) - GROUP_ORDER.indexOf(b.group) ||
        a.id.localeCompare(b.id),
    )
    .map((x) => x.id);
  const litFrame: Record<string, number> = {};
  applyOrder.forEach((id, k) => {
    litFrame[id] = applyStart + APPLY_LEAD + k * LIT_STEP;
  });

  // nó "planejado": a faísca clica nele quando o bloco aparece (ou foi alterado numa edição)
  const plannedFrame: Record<string, number> = {};
  const clicks: { id: string; f: number }[][] = steps.map(() => []);
  const ids = new Set(data.nodes.map((x) => x.id));
  const plan = (i: number, id: string, f: number) => {
    if (!ids.has(id)) return;
    clicks[i].push({ id, f });
    plannedFrame[id] = Math.min(plannedFrame[id] ?? Infinity, f);
  };
  steps.forEach((s, i) => {
    if (s.kind !== "write" || s.code === undefined) return;
    const bs = beats[i];
    if (bs) {
      bs.forEach((b, k) => b.id && plan(i, b.id, starts[i] + BEAT_START + k * BEAT_FRAMES + CLICK_AT));
      return;
    }
    const changed = new Set(s.changed ?? []);
    let k = 0;
    s.code.split("\n").forEach((l, line) => {
      const m = /^resource\s+"([^"]+)"\s+"([^"]+)"/.exec(l);
      if (m && changed.has(line + 1)) plan(i, `${m[1]}.${m[2]}`, starts[i] + BEAT_START + 12 + (k++) * BEAT_FRAMES);
    });
  });

  // verify: os nós (na ordem do apply) divididos entre os passos verify
  const visits: string[][] = steps.map(() => []);
  const checkFrame: Record<string, number> = {};
  verifyIdx.forEach((i, k) => {
    visits[i] = applyOrder.slice(k * perVerify, (k + 1) * perVerify);
    visits[i].forEach((id, j) => {
      checkFrame[id] = starts[i] + VISIT_LEAD + j * VISIT_STEP;
    });
  });

  return {
    intro,
    starts,
    durations,
    stepsEnd: acc,
    total: acc + CARD_FRAMES,
    applyIndex,
    applyStart,
    applyOrder,
    litFrame,
    plannedFrame,
    clicks,
    beats,
    visits,
    checkFrame,
  };
};
