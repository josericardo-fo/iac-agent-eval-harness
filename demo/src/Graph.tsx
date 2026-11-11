import {
  Easing,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { reduceEdges } from "./edges";
import { iconFor } from "./icons";
import { typeLabel } from "./labels";
import { GROUPS, ICON, type Layout } from "./layout";
import type { Timeline } from "./timeline";
import type { SceneData } from "./types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const EDGE_FRAMES = 20;

export const Panels = ({ layout }: { layout: Layout }) => (
  <>
    {layout.panels.map((p) => (
      <div
        key={p.group}
        style={{
          position: "absolute",
          left: p.x,
          top: p.y,
          width: p.w,
          height: p.h,
          borderRadius: 24,
          background: "rgba(148,163,184,0.045)",
          border: "1px solid rgba(148,163,184,0.14)",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "18px 20px",
            fontSize: 18,
            letterSpacing: 2,
            textTransform: "uppercase",
            color: "#94a3b8",
            fontWeight: 600,
          }}
        >
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: 5,
              background: GROUPS[p.group].color,
            }}
          />
          {GROUPS[p.group].title}
        </div>
      </div>
    ))}
  </>
);

const bez = (a: number, b: number, c: number, t: number) =>
  (1 - t) * (1 - t) * a + 2 * (1 - t) * t * b + t * t * c;

export const Edges = ({
  data,
  tl,
  layout,
}: {
  data: SceneData;
  tl: Timeline;
  layout: Layout;
}) => {
  const frame = useCurrentFrame();
  const edges = reduceEdges(data.edges);
  return (
    <svg
      width={1920}
      height={1080}
      style={{ position: "absolute", left: 0, top: 0, pointerEvents: "none" }}
    >
      {edges.map(([from, to], i) => {
        const a = layout.placed[from];
        const b = layout.placed[to];
        const start = tl.litFrame[to];
        if (!a || !b || start === undefined) return null;
        const p = interpolate(frame, [start, start + EDGE_FRAMES], [0, 1], {
          ...clamp,
          easing: Easing.bezier(0.4, 0, 0.2, 1),
        });
        if (p <= 0) return null;
        const mx = (a.cx + b.cx) / 2;
        const my = (a.cy + b.cy) / 2;
        const dx = b.cx - a.cx;
        const dy = b.cy - a.cy;
        const len = Math.hypot(dx, dy) || 1;
        const bend = 0.16 * len * (i % 2 === 0 ? 1 : -1);
        const cx = mx - (dy / len) * bend;
        const cy = my + (dx / len) * bend;
        const color = GROUPS[b.node.group].color;
        // forte enquanto a onda do alvo acende; depois vira uma linha tênue
        const strongEnd = start + 3 * EDGE_FRAMES;
        const strong = interpolate(frame, [strongEnd, strongEnd + 20], [1, 0], clamp);
        const level = 0.12 + (0.8 - 0.12) * strong;
        const dotT = Math.min(1, p);
        return (
          <g key={`${from}>${to}`}>
            <path
              d={`M${a.cx} ${a.cy} Q${cx} ${cy} ${b.cx} ${b.cy}`}
              pathLength={1}
              fill="none"
              stroke={color}
              strokeWidth={2 + strong}
              strokeLinecap="round"
              strokeDasharray={1}
              strokeDashoffset={1 - p}
              opacity={level}
            />
            {p < 1 && strong > 0 ? (
              <circle
                cx={bez(a.cx, cx, b.cx, dotT)}
                cy={bez(a.cy, cy, b.cy, dotT)}
                r={5}
                fill="#fff"
                opacity={0.95}
              />
            ) : null}
          </g>
        );
      })}
    </svg>
  );
};

const Fallback = ({ type }: { type: string }) => (
  <div
    style={{
      width: ICON,
      height: ICON,
      borderRadius: 16,
      border: "2px solid #64748b",
      background: "#1e293b",
      color: "#cbd5e1",
      fontSize: 13,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      textAlign: "center",
      padding: 6,
      boxSizing: "border-box",
      wordBreak: "break-all",
      fontFamily: "ui-monospace, Menlo, monospace",
    }}
  >
    {type.replace("aws_", "")}
  </div>
);

const Node = ({
  id,
  type,
  group,
  cx,
  cy,
  lit,
  planned,
  checked,
  width,
}: {
  id: string;
  type: string;
  group: keyof typeof GROUPS;
  cx: number;
  cy: number;
  lit: number | undefined;
  planned: number | undefined;
  checked: number | undefined;
  width: number;
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const icon = iconFor(type, id);
  const name = id.split(".").slice(1).join(".");
  const t = lit === undefined ? 0 : frame - lit;
  const on = interpolate(t, [0, 14], [0, 1], clamp);
  const pop = t < 0 ? 0 : spring({ frame: t, fps, config: { damping: 12 }, durationInFrames: 24 });
  const flash = interpolate(t, [0, 10, 40], [0, 1, 0.55], clamp);
  const color = GROUPS[group].color;
  // "planejado": bloco já digitado no código, ainda não aplicado
  const pl = planned === undefined ? 0 : interpolate(frame - planned, [0, 12], [0, 1], clamp);
  const base = 0.12 + 0.3 * pl;
  // verify: anel "conferido" (teal) quando a faísca visita o nó
  const ck = checked === undefined ? -1 : frame - checked;
  const ring = ck < 0 ? 0 : interpolate(ck, [0, 18], [0, 1], clamp);
  const glow = flash * on;
  return (
    <div
      style={{
        position: "absolute",
        left: cx - width / 2,
        top: cy - ICON / 2 - 8,
        width,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      <div
        style={{
          position: "relative",
          width: ICON,
          height: ICON,
          opacity: base + (1 - base) * on,
          filter: `grayscale(${1 - on})`,
          scale: t < 0 ? 1 : 0.85 + 0.15 * pop,
          borderRadius: 16,
          boxShadow: glow > 0 ? `0 0 ${46 * glow}px ${10 * glow}px ${color}88` : "none",
        }}
      >
        {pl > 0 && on < 1 ? (
          <div
            style={{
              position: "absolute",
              inset: -6,
              borderRadius: 20,
              border: `2px dashed ${color}`,
              opacity: pl * (1 - on),
            }}
          />
        ) : null}
        {ck >= 0 ? (
          <div
            style={{
              position: "absolute",
              inset: -8 - 14 * ring,
              borderRadius: 24 + 10 * ring,
              border: "3px solid #2dd4bf",
              opacity: ck < 18 ? 1 - ring : 0,
            }}
          />
        ) : null}
        {icon ? (
          <Img
            src={staticFile(`icons/${icon}.svg`)}
            style={{ width: ICON, height: ICON, display: "block" }}
          />
        ) : (
          <Fallback type={type} />
        )}
      </div>
      <div
        style={{
          marginTop: 10,
          textAlign: "center",
          width,
          opacity: 0.25 + 0.2 * pl + (1 - 0.25 - 0.2 * pl) * on,
        }}
      >
        <div style={{ fontSize: 19, fontWeight: 600, color: "#f1f5f9", lineHeight: 1.15 }}>
          {typeLabel(type)}
        </div>
        <div
          style={{
            marginTop: 3,
            fontSize: 16,
            color: "#94a3b8",
            fontFamily: "ui-monospace, Menlo, monospace",
            overflowWrap: "anywhere",
            lineHeight: 1.1,
          }}
        >
          {name}
        </div>
      </div>
      {t >= 0 ? (
        <div
          style={{
            position: "absolute",
            top: -10,
            left: width / 2 + ICON / 2 - 22,
            scale: pop,
            opacity: interpolate(t, [0, 6], [0, 1], clamp),
            display: "flex",
            alignItems: "center",
            gap: 3,
            whiteSpace: "nowrap",
            background: ck >= 0 ? "#0d9488" : "#16a34a",
            color: "#fff",
            fontSize: 13,
            fontWeight: 700,
            borderRadius: 12,
            padding: "2px 8px 2px 6px",
          }}
        >
          <svg width="12" height="12" viewBox="0 0 12 12">
            <path d="M2 6.5 L5 9 L10 3" stroke="#fff" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          no ar
        </div>
      ) : null}
    </div>
  );
};

export const Nodes = ({
  data,
  tl,
  layout,
}: {
  data: SceneData;
  tl: Timeline;
  layout: Layout;
}) => {
  return (
    <>
      {data.nodes.map((n) => {
        const p = layout.placed[n.id];
        const lit = tl.litFrame[n.id];
        return (
          <Node
            key={n.id}
            id={n.id}
            type={n.type}
            group={n.group}
            cx={p.cx}
            cy={p.cy}
            lit={lit}
            planned={tl.plannedFrame[n.id]}
            width={layout.cellW[n.group]}
            checked={tl.checkFrame[n.id]}
          />
        );
      })}
    </>
  );
};
