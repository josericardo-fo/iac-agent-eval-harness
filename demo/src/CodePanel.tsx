import { interpolate, useCurrentFrame } from "remotion";
import { CODE_CARD, HEAD, LH, TAB_W, TAB_X, VIEW_TOP, VIS } from "./layout";
import {
  BEAT_FADE,
  computeView,
  DIM,
  tabAt,
  termLayout,
  termScroll,
  VIEW_H,
  type Tab,
} from "./panel";
import type { Timeline } from "./timeline";
import type { SceneData, StepKind } from "./types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const MONO = "ui-monospace, SFMono-Regular, Menlo, monospace";
const SANS = "'Avenir Next', 'Helvetica Neue', Helvetica, Arial, sans-serif";
const KEYWORDS =
  /^(resource|data|variable|output|provider|terraform|locals|module|required_providers|required_version|for_each|count|dynamic|depends_on|true|false|null)$/;

// Tokenizador simples: comentário, string, número, palavra-chave.
const TOKEN = /(#.*$|\/\/.*$)|("(?:[^"\\]|\\.)*")|(\b\d+(?:\.\d+)*\b)|([A-Za-z_][\w-]*)/g;
const tint = (line: string) => {
  const out: React.ReactNode[] = [];
  let last = 0;
  let k = 0;
  for (const m of line.matchAll(TOKEN)) {
    const i = m.index ?? 0;
    if (i > last) out.push(line.slice(last, i));
    const color = m[1]
      ? "#64748b"
      : m[2]
        ? "#86efac"
        : m[3]
          ? "#fdba74"
          : KEYWORDS.test(m[4])
            ? "#c4b5fd"
            : null;
    out.push(
      color ? (
        <span key={k++} style={{ color }}>
          {m[0]}
        </span>
      ) : (
        m[0]
      ),
    );
    last = i + m[0].length;
  }
  if (last < line.length) out.push(line.slice(last));
  return out;
};

const OK_KINDS: StepKind[] = ["verify", "plan", "apply", "done"];
const RED = "#f87171";
const GREEN = "#86efac";

const Terminal = ({ data, tl }: { data: SceneData; tl: Timeline }) => {
  const frame = useCurrentFrame();
  const entries = termLayout(data);
  const scroll = termScroll(data, tl, frame);
  let newest = -1;
  tl.starts.forEach((s, i) => {
    if (frame >= s) newest = i;
  });
  return (
    <>
      {entries.map((e, i) => {
        if (i > newest) return null;
        const step = data.steps[i];
        const t = frame - tl.starts[i];
        const inn = interpolate(t, [0, 9], [0, 1], clamp);
        const lineIn = interpolate(t, [10, 18], [0, 1], clamp);
        const bad = step.kind === "error";
        const ok = OK_KINDS.includes(step.kind);
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: 10,
              right: 10,
              top: e.y - scroll,
              height: e.h - 8,
              paddingLeft: 46,
              boxSizing: "border-box",
              opacity: inn,
              translate: `0px ${(1 - inn) * 14}px`,
              borderRadius: 10,
              background: i === newest ? (bad ? "rgba(248,113,113,0.1)" : "rgba(148,163,184,0.07)") : "transparent",
              whiteSpace: "nowrap",
              overflow: "hidden",
            }}
          >
            <div style={{ fontFamily: MONO, fontSize: 21, height: 32, lineHeight: "32px", color: bad ? RED : "#e2e8f0" }}>
              {bad ? "✗ " : step.command ? <span style={{ color: "#64748b" }}>$ </span> : null}
              {e.head}
            </div>
            {e.lines.map((ln, k) => (
              <div
                key={k}
                style={{
                  fontFamily: SANS,
                  fontSize: 21,
                  height: 28,
                  lineHeight: "28px",
                  opacity: lineIn,
                  color: bad ? "#fca5a5" : ok && step.summary ? GREEN : "#94a3b8",
                }}
              >
                {ok && step.summary && !bad ? "✓ " : ""}
                {ln}
              </div>
            ))}
          </div>
        );
      })}
    </>
  );
};

const Code = ({ data, tl }: { data: SceneData; tl: Timeline }) => {
  const frame = useCurrentFrame();
  const v = computeView(data, tl, frame);
  const first = Math.max(0, Math.floor(v.scroll) - 1);
  const last = Math.min(v.shown, first + VIS + 3);
  const gutter = String(Math.max(v.lines.length, 1)).length;
  const dim = v.marks.size > 0;
  const accent = v.tone === "apply" ? "#4ade80" : "#fbbf24";
  const tint2 = v.tone === "apply" ? "rgba(74,222,128,0.16)" : "rgba(251,191,36,0.16)";
  const rows = [];
  for (let i = first; i < last; i++) {
    const marked = v.marks.has(i);
    const f = v.fresh && i >= v.fresh.start && i <= v.fresh.end ? interpolate(frame - v.fresh.since, [0, BEAT_FADE], [0, 1], clamp) : 1;
    rows.push(
      <div
        key={i}
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: (i - v.scroll) * LH + (1 - f) * 8,
          height: LH,
          display: "flex",
          alignItems: "center",
          opacity: (dim && !marked ? DIM : 1) * f,
          background: marked ? tint2 : "transparent",
          borderLeft: `3px solid ${marked ? accent : "transparent"}`,
        }}
      >
        <span style={{ width: gutter * 10 + 22, textAlign: "right", paddingRight: 14, color: "#475569", flexShrink: 0 }}>
          {i + 1}
        </span>
        <span style={{ whiteSpace: "pre", color: "#cbd5e1" }}>{tint(v.lines[i])}</span>
      </div>,
    );
  }
  return v.lines.length === 0 || v.shown === 0 ? (
    <div style={{ padding: "8px 24px", color: "#475569", fontStyle: "italic" }}>(empty file)</div>
  ) : (
    <>{rows}</>
  );
};

const TABS: { id: Tab; label: string; color: string }[] = [
  { id: "terminal", label: "terminal", color: "#38bdf8" },
  { id: "code", label: "main.tf", color: "#fbbf24" },
];

export const CodePanel = ({ tl, data }: { tl: Timeline; data: SceneData }) => {
  const frame = useCurrentFrame();
  const { tab, since } = tabAt(data, tl, frame);
  const fade = interpolate(frame - since, [0, 8], [0.2, 1], clamp);
  const tabs = data.code ? TABS : TABS.slice(0, 1);
  return (
    <div
      style={{
        position: "absolute",
        left: CODE_CARD.x,
        top: CODE_CARD.y,
        width: CODE_CARD.w,
        height: CODE_CARD.h,
        borderRadius: 20,
        background: "rgba(10,15,29,0.92)",
        border: "1px solid rgba(148,163,184,0.18)",
        boxSizing: "border-box",
        overflow: "hidden",
        fontFamily: MONO,
        fontSize: 16,
      }}
    >
      <div style={{ height: HEAD, borderBottom: "1px solid rgba(148,163,184,0.14)" }} />
      {tabs.map((t, i) => {
        const active = t.id === tab;
        return (
          <div
            key={t.id}
            style={{
              position: "absolute",
              left: TAB_X(i) - CODE_CARD.x,
              top: 10,
              width: TAB_W,
              height: HEAD - 10,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: 10,
              fontSize: 20,
              color: active ? "#f1f5f9" : "#64748b",
              background: active ? "rgba(148,163,184,0.12)" : "transparent",
              borderRadius: "10px 10px 0 0",
              borderBottom: `3px solid ${active ? t.color : "transparent"}`,
            }}
          >
            <span style={{ width: 10, height: 10, borderRadius: 5, background: t.color, opacity: active ? 1 : 0.4 }} />
            {t.label}
          </div>
        );
      })}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: VIEW_TOP - CODE_CARD.y,
          height: VIEW_H,
          overflow: "hidden",
          opacity: fade,
        }}
      >
        {tab === "terminal" ? <Terminal data={data} tl={tl} /> : <Code data={data} tl={tl} />}
      </div>
    </div>
  );
};
