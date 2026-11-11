import { Easing, interpolate, useCurrentFrame } from "remotion";
import { CODE_CARD, type Layout } from "./layout";
import { computeView, lineY, termAnchor } from "./panel";
import type { Timeline } from "./timeline";
import type { SceneData } from "./types";

type Pt = { x: number; y: number };
// Ponto que pode mudar com o tempo (o terminal e o código rolam).
type At = (frame: number) => Pt;
// `click`: a faísca para no nó e "clica" nele no frame `f`
type Waypoint = { f: number; at: At; click?: boolean };

const TRAIL = 6;
const TRAVEL = 14; // frames de viagem entre âncoras
const PRESS = 10; // duração da animação de clique
const RIPPLE = 22; // duração da onda que sai do nó clicado
const ease = Easing.bezier(0.45, 0, 0.2, 1);

// Âncoras da faísca: sempre no elemento em que o agente atua naquele passo.
const buildWaypoints = (data: SceneData, tl: Timeline, layout: Layout): Waypoint[] => {
  const wps: Waypoint[] = [];
  const node = (id: string): At => () => ({
    x: layout.placed[id].cx,
    y: layout.placed[id].cy - 8,
  });
  const codeEnd: At = (frame) => {
    const v = computeView(data, tl, frame);
    return { x: CODE_CARD.x + CODE_CARD.w - 22, y: lineY(v.cursor, v.scroll) };
  };
  data.steps.forEach((s, i) => {
    const start = tl.starts[i];
    const terminal: At = (frame) => termAnchor(data, tl, i, frame);
    switch (s.kind) {
      case "write":
      case "plan":
        wps.push({ f: start + 4, at: s.code !== undefined || s.kind === "plan" ? codeEnd : terminal });
        for (const c of tl.clicks[i]) wps.push({ f: c.f, at: node(c.id), click: true });
        break;
      case "apply":
        if (tl.applyOrder.length === 0) wps.push({ f: start + 4, at: terminal });
        for (const id of tl.applyOrder) wps.push({ f: tl.litFrame[id], at: node(id) });
        break;
      case "verify":
        wps.push({ f: start + 4, at: terminal });
        for (const id of tl.visits[i]) wps.push({ f: tl.checkFrame[id], at: node(id) });
        break;
      default:
        wps.push({ f: start + 4, at: terminal });
    }
  });
  return wps;
};

const positionAt = (wps: Waypoint[], frame: number): Pt => {
  let k = 0;
  wps.forEach((w, i) => {
    if (frame >= w.f) k = i;
  });
  const cur = wps[k].at(frame);
  const next = wps[k + 1];
  if (!next || frame < wps[k].f && k === 0) return cur;
  // num clique, chega 3 frames antes para "apertar" já parada
  const arrive = next.click ? next.f - 3 : next.f;
  const d = Math.max(1, Math.min(TRAVEL, arrive - wps[k].f));
  const t = interpolate(frame, [arrive - d, arrive], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: ease,
  });
  const to = next.at(frame);
  return { x: cur.x + (to.x - cur.x) * t, y: cur.y + (to.y - cur.y) * t };
};

const Star = ({ size, glow }: { size: number; glow: number }) => (
  <svg width={size * 4} height={size * 4} viewBox="-40 -40 80 80">
    <defs>
      <radialGradient id="spark-glow">
        <stop offset="0" stopColor="#fde68a" stopOpacity={0.9 * glow} />
        <stop offset="0.35" stopColor="#fbbf24" stopOpacity={0.35 * glow} />
        <stop offset="1" stopColor="#f59e0b" stopOpacity={0} />
      </radialGradient>
    </defs>
    <circle r={38} fill="url(#spark-glow)" />
    <path
      d="M0 -17 C2 -5 5 -2 17 0 C5 2 2 5 0 17 C-2 5 -5 2 -17 0 C-5 -2 -2 -5 0 -17 Z"
      fill="#fff7d6"
    />
  </svg>
);

// Fator de "aperto" (0 = solta, 1 = apertada) do clique mais recente.
const pressAt = (wps: Waypoint[], frame: number) => {
  let p = 0;
  for (const w of wps) {
    if (!w.click) continue;
    const t = frame - w.f;
    if (t >= -3 && t <= PRESS) p = Math.max(p, interpolate(t, [-3, 0, PRESS], [0, 1, 0]));
  }
  return p;
};

export const Spark = ({
  data,
  tl,
  layout,
}: {
  data: SceneData;
  tl: Timeline;
  layout: Layout;
}) => {
  const frame = useCurrentFrame();
  const fadeOut = interpolate(frame, [tl.stepsEnd - 30, tl.stepsEnd - 6], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const wps = buildWaypoints(data, tl, layout);
  if (fadeOut <= 0 || wps.length === 0) return null;
  const pulse = 0.85 + 0.15 * Math.sin(frame / 4);
  const press = pressAt(wps, frame);
  const items = [];
  for (let k = TRAIL; k >= 0; k--) {
    const pos = positionAt(wps, Math.max(0, frame - k * 2));
    const size = k === 0 ? 12 * (1 - 0.35 * press) : 12 * (1 - k / (TRAIL + 2));
    items.push(
      <div
        key={k}
        style={{
          position: "absolute",
          left: pos.x - size * 2,
          top: pos.y - size * 2,
          opacity: (k === 0 ? 1 : 0.22 * (1 - k / (TRAIL + 1))) * fadeOut,
        }}
      >
        <Star size={size} glow={k === 0 ? pulse + 0.6 * press : 0.6} />
      </div>,
    );
  }
  // onda que se espalha do nó no clique
  const ripples = wps.flatMap((w, i) => {
    const t = frame - w.f;
    if (!w.click || t < 0 || t > RIPPLE) return [];
    const p = w.at(frame);
    const e = Easing.out(Easing.cubic)(t / RIPPLE);
    const r = 18 + 62 * e;
    return [
      <div
        key={`r${i}`}
        style={{
          position: "absolute",
          left: p.x - r,
          top: p.y - r,
          width: 2 * r,
          height: 2 * r,
          borderRadius: r,
          border: "3px solid #fde68a",
          boxShadow: "0 0 12px 2px rgba(251,191,36,0.5)",
          opacity: (1 - e) * fadeOut,
        }}
      />,
    ];
  });
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      {ripples}
      {items}
    </div>
  );
};
