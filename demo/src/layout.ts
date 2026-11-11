import type { GraphNode, GroupId, SceneData } from "./types";

export const W = 1920;
export const H = 1080;

export const GROUPS: Record<GroupId, { title: string; color: string }> = {
  rede: { title: "Rede", color: "#38bdf8" },
  dados: { title: "Dados", color: "#a78bfa" },
  computacao: { title: "Computação", color: "#4ade80" },
  identidade: { title: "Identidade", color: "#f472b6" },
  outros: { title: "Outros", color: "#94a3b8" },
};

const ORDER: GroupId[] = ["rede", "dados", "computacao", "identidade", "outros"];

export const STAGE_TOP = 160;
export const CODE_CARD = { x: 60, y: 170, w: 640, h: 700 };
// geometria interna do painel esquerdo (abas + janela de linhas)
export const HEAD = 56;
export const LH = 26; // altura da linha (px)
export const VIS = 24; // linhas visíveis
export const VIEW_TOP = CODE_CARD.y + HEAD + 10; // topo da janela (coordenada de tela)
export const TAB_W = 170;
export const TAB_X = (i: number) => CODE_CARD.x + 20 + i * (TAB_W + 8); // 0 terminal, 1 main.tf
export const GRAPH_LEFT = CODE_CARD.x + CODE_CARD.w + 40;
export const GRAPH_RIGHT = W - 60;
const GAP = 20;
const PAD = 20;
const TITLE_H = 54;
const CELL_H = 180;
export const ICON = 76;

export type Panel = {
  group: GroupId;
  x: number;
  y: number;
  w: number;
  h: number;
};
export type Placed = { node: GraphNode; cx: number; cy: number };
export type Layout = {
  panels: Panel[];
  placed: Record<string, Placed>;
  cellW: Record<string, number>;
};

export const computeLayout = (data: SceneData, graphLeft = GRAPH_LEFT): Layout => {
  const groups = ORDER.filter((g) => data.nodes.some((n) => n.group === g));
  const info = groups.map((g) => {
    const nodes = data.nodes
      .filter((n) => n.group === g)
      .sort((a, b) => a.wave - b.wave || a.id.localeCompare(b.id));
    const cols = nodes.length > 9 ? 5 : nodes.length > 4 ? 3 : nodes.length > 2 ? 2 : 1;
    return { g, nodes, cols, rows: Math.ceil(nodes.length / cols) };
  });
  const maxRows = info.reduce((m, i) => Math.max(m, i.rows), 1);
  const panelH = maxRows * CELL_H + TITLE_H + PAD;
  const weights = info.map((i) => Math.max(i.cols, 1.7) + 0.35);
  const sum = weights.reduce((a, b) => a + b, 0);
  const avail = GRAPH_RIGHT - graphLeft - GAP * (info.length - 1);

  const panels: Panel[] = [];
  const placed: Record<string, Placed> = {};
  const cellWs: Record<string, number> = {};
  let x = graphLeft;
  info.forEach((i, idx) => {
    const w = (avail * weights[idx]) / sum;
    panels.push({ group: i.g, x, y: STAGE_TOP + 5, w, h: panelH });
    const cellW = (w - 2 * PAD) / i.cols;
    cellWs[i.g] = cellW;
    const bodyH = panelH - TITLE_H - PAD;
    const top = STAGE_TOP + 5 + TITLE_H + (bodyH - i.rows * CELL_H) / 2;
    i.nodes.forEach((node, k) => {
      const col = k % i.cols;
      const row = Math.floor(k / i.cols);
      placed[node.id] = {
        node,
        cx: x + PAD + cellW * (col + 0.5),
        cy: top + CELL_H * (row + 0.5) - 14,
      };
    });
    x += w + GAP;
  });
  return { panels, placed, cellW: cellWs };
};
