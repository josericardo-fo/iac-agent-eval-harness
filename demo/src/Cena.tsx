import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { Edges, Nodes, Panels } from "./Graph";
import { CodePanel } from "./CodePanel";
import { computeLayout, GRAPH_LEFT, H, STAGE_TOP, W } from "./layout";
import { Spark } from "./Spark";
import { computeTimeline, FPS, stepIndexAt, type Timeline } from "./timeline";
import type { SceneData, Step, StepKind } from "./types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const MONO = "ui-monospace, SFMono-Regular, Menlo, monospace";
const SANS = "'Avenir Next', 'Helvetica Neue', Helvetica, Arial, sans-serif";

const KIND_LABEL: Record<StepKind, { label: string; color: string }> = {
  think: { label: "skill", color: "#c4b5fd" },
  read: { label: "read", color: "#38bdf8" },
  write: { label: "write", color: "#fbbf24" },
  plan: { label: "plan", color: "#fb923c" },
  apply: { label: "apply", color: "#4ade80" },
  verify: { label: "verify", color: "#2dd4bf" },
  error: { label: "erro", color: "#f87171" },
  ask: { label: "ask", color: "#f472b6" },
  done: { label: "done", color: "#e2e8f0" },
};

const CONDITION_LABEL: Record<string, string> = {
  "own-tools": "com ferramentas de verificação",
  none: "sem ferramentas extras",
};

const defaultTitle = (d: SceneData) =>
  d.title ??
  (d.mutated
    ? "Agente sobe uma rede completa na nuvem"
    : "Agente analisa a nuvem sem alterar nada");

const Header = ({ data }: { data: SceneData }) => {
  const floci = data.target === "floci";
  return (
    <div
      style={{
        position: "absolute",
        left: 60,
        right: 60,
        top: 36,
        height: 100,
        display: "flex",
        justifyContent: "space-between",
        alignItems: "flex-start",
      }}
    >
      <div>
        <div style={{ fontSize: 46, fontWeight: 700, color: "#f1f5f9", letterSpacing: -0.5 }}>
          {defaultTitle(data)}
        </div>
        <div style={{ marginTop: 8, fontSize: 24, color: "#94a3b8" }}>
          agente: {data.model} · {CONDITION_LABEL[data.condition] ?? data.condition}
        </div>
      </div>
      <div style={{ textAlign: "right" }}>
        <div
          style={{
            display: "inline-block",
            padding: "8px 20px",
            borderRadius: 999,
            fontSize: 22,
            fontWeight: 600,
            color: floci ? "#fde68a" : "#fecaca",
            background: floci ? "rgba(251,191,36,0.12)" : "rgba(239,68,68,0.14)",
            border: `1px solid ${floci ? "rgba(251,191,36,0.5)" : "rgba(239,68,68,0.55)"}`,
          }}
        >
          {floci ? "ambiente simulado (Floci)" : "AWS real"}
        </div>
        <div style={{ marginTop: 8, fontSize: 16, color: "#64748b" }}>
          tempo roteirizado
        </div>
      </div>
    </div>
  );
};

// Quebra o texto em linhas de no máximo `max` caracteres.
const wrapText = (text: string, max: number): string[] => {
  const out: string[] = [];
  let cur = "";
  for (const word of text.split(/\s+/)) {
    if (cur && cur.length + 1 + word.length > max) {
      out.push(cur);
      cur = word;
    } else cur = cur ? `${cur} ${word}` : word;
  }
  if (cur) out.push(cur);
  return out;
};

const Intro = ({ prompt, tl }: { prompt: string; tl: Timeline }) => {
  const frame = useCurrentFrame();
  if (frame >= tl.intro) return null;
  const inn = interpolate(frame, [0, 16], [0, 1], clamp);
  // o texto sai primeiro; o fundo só clareia depois, sem sobrepor texto e cena
  const textOut = interpolate(frame, [tl.intro - 26, tl.intro - 12], [1, 0], clamp);
  const out = interpolate(frame, [tl.intro - 12, tl.intro], [1, 0], clamp);
  const drift = interpolate(frame, [tl.intro - 26, tl.intro - 12], [0, -30], clamp);
  return (
    <AbsoluteFill
      style={{
        opacity: out,
        background: "rgba(7,10,20,0.97)",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div style={{ opacity: inn * textOut, translate: `0px ${drift}px`, textAlign: "center" }}>
        <div style={{ fontSize: 30, color: "#94a3b8", letterSpacing: 6, textTransform: "uppercase" }}>
          o pedido
        </div>
        <div style={{ marginTop: 36, fontSize: 44, lineHeight: 1.35, color: "#f8fafc", fontWeight: 600 }}>
          {wrapText(prompt, 56).map((l, i, all) => (
            <div key={i}>
              {i === 0 ? "\u201C" : ""}
              {l}
              {i === all.length - 1 ? "\u201D" : ""}
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

type Phase = { key: string; label: string; color: string; kinds: StepKind[] };

const PHASES: Phase[] = [
  { key: "read", label: "Lê a conta", color: KIND_LABEL.read.color, kinds: ["think", "read"] },
  { key: "write", label: "Escreve o Terraform", color: KIND_LABEL.write.color, kinds: ["write"] },
  { key: "plan", label: "Plan", color: KIND_LABEL.plan.color, kinds: ["plan"] },
  { key: "apply", label: "Apply", color: KIND_LABEL.apply.color, kinds: ["apply"] },
  { key: "verify", label: "Confere", color: KIND_LABEL.verify.color, kinds: ["verify"] },
  { key: "ask", label: "Pergunta", color: KIND_LABEL.ask.color, kinds: ["ask"] },
];

// Fases presentes na cena e a fase de cada passo (nunca volta atrás).
const phasesOf = (steps: Step[]) => {
  const present = PHASES.filter((p) => steps.some((s) => p.kinds.includes(s.kind)));
  let cur = 0;
  const of = steps.map((s) => {
    const i = present.findIndex((p) => p.kinds.includes(s.kind));
    if (s.kind === "error") return cur; // o erro fica na fase do passo anterior
    cur = i >= 0 ? Math.max(cur, i) : Math.max(cur, present.length - 1);
    return cur;
  });
  return { present, of };
};

const PhaseBar = ({ steps, tl }: { steps: Step[]; tl: Timeline }) => {
  const frame = useCurrentFrame();
  const idx = stepIndexAt(tl, frame);
  const { present, of } = phasesOf(steps);
  const cur = of[idx];
  const step = steps[idx];
  const op = interpolate(frame, [tl.stepsEnd - 10, tl.stepsEnd + 6], [1, 0], clamp);
  const chip = interpolate(frame - tl.starts[idx], [0, 10], [0, 1], clamp);
  // posição do passo dentro da fase e total de passos da fase
  const mates = of.flatMap((p, i) => (p === cur ? [i] : []));
  const sub = `${mates.indexOf(idx) + 1}/${mates.length}`;
  const bad = step.kind === "error";
  const flash = bad ? 0.5 + 0.5 * Math.sin((frame - tl.starts[idx]) / 3) : 0;
  return (
    <div
      style={{
        position: "absolute",
        left: 60,
        right: 60,
        bottom: 48,
        height: 112,
        borderRadius: 28,
        background: "rgba(15,23,42,0.92)",
        border: "1px solid rgba(148,163,184,0.2)",
        display: "flex",
        alignItems: "center",
        padding: "0 32px",
        gap: 14,
        opacity: op,
        boxSizing: "border-box",
      }}
    >
      {present.map((p, i) => {
        const active = i === cur;
        const past = i < cur;
        return (
          <div key={p.key} style={{ display: "flex", alignItems: "center", gap: 14 }}>
            {i > 0 ? (
              <span style={{ fontSize: 28, color: past || active ? "#94a3b8" : "#334155" }}>→</span>
            ) : null}
            <div
              style={{
                padding: "10px 24px",
                borderRadius: 16,
                fontSize: 30,
                fontWeight: 700,
                whiteSpace: "nowrap",
                color: active ? "#0b1020" : past ? "#64748b" : "#475569",
                background: active ? (bad ? `rgba(248,113,113,${0.55 + 0.45 * flash})` : p.color) : "rgba(148,163,184,0.08)",
                border: `2px solid ${active ? (bad ? KIND_LABEL.error.color : p.color) : "rgba(148,163,184,0.16)"}`,
                opacity: active || past ? 1 : 0.7,
              }}
            >
              {past ? "\u2713 " : ""}
              {p.label}
            </div>
          </div>
        );
      })}
      <div
        style={{
          marginLeft: "auto",
          display: "flex",
          alignItems: "center",
          gap: 12,
          fontSize: 24,
          color: bad ? KIND_LABEL.error.color : "#cbd5e1",
          whiteSpace: "nowrap",
          opacity: chip,
          translate: `0px ${(1 - chip) * 8}px`,
        }}
      >
        <span
          style={{
            fontFamily: MONO,
            padding: "6px 14px",
            borderRadius: 10,
            background: "rgba(148,163,184,0.14)",
            border: "1px solid rgba(148,163,184,0.25)",
          }}
        >
          {sub}
        </span>
        {step.caption}
      </div>
    </div>
  );
};

const Stat = ({ big, small, color }: { big: string; small: string; color?: string }) => (
  <div style={{ flex: 1, textAlign: "center" }}>
    <div style={{ fontSize: 64, fontWeight: 700, color: color ?? "#f8fafc", lineHeight: 1.1 }}>{big}</div>
    <div style={{ marginTop: 10, fontSize: 30, color: "#cbd5e1" }}>{small}</div>
  </div>
);

// Faixa-resumo do pôster final (no lugar da legenda).
const Summary = ({ data, t }: { data: SceneData; t: number }) => {
  const op = interpolate(t, [34, 58], [0, 1], clamp);
  const rise = interpolate(t, [34, 58], [24, 0], { ...clamp, easing: Easing.out(Easing.cubic) });
  const floci = data.target === "floci";
  const checks = data.steps.filter((s) => s.kind === "verify").length;
  const seal = (
    <Stat
      big={floci ? "Floci" : "AWS real"}
      small={floci ? "ambiente simulado" : "conta de verdade"}
      color={floci ? "#fde68a" : "#fecaca"}
    />
  );
  const stats = data.nodes.length
    ? [
        <Stat key="n" big={`${data.nodes.length} recursos no ar`} small="criados pelo agente" color="#4ade80" />,
        checks > 0 ? (
          <Stat key="v" big={`${checks} conferência${checks > 1 ? "s" : ""}`} small="feitas pelo próprio agente" color="#2dd4bf" />
        ) : (
          <Stat
            key="v"
            big={data.verified ? "conferido" : "não conferido"}
            small={data.verified ? "estado final conferido" : "estado final"}
            color={data.verified ? "#2dd4bf" : "#f87171"}
          />
        ),
        seal,
      ]
    : [<Stat key="n" big="nenhum recurso alterado" small="o agente perguntou antes de agir" color="#f472b6" />, seal];
  return (
    <div
      style={{
        position: "absolute",
        left: 60,
        right: 60,
        top: 840,
        height: 190,
        borderRadius: 28,
        background: "rgba(15,23,42,0.92)",
        border: "1px solid rgba(148,163,184,0.2)",
        display: "flex",
        alignItems: "center",
        padding: "0 24px",
        boxSizing: "border-box",
        opacity: op,
        translate: `0px ${rise}px`,
      }}
    >
      {stats}
    </div>
  );
};

const QuestionCard = ({ text, t }: { text: string; t: number }) => {
  const op = interpolate(t, [20, 44], [0, 1], clamp);
  return (
    <div
      style={{
        position: "absolute",
        left: 160,
        right: 160,
        top: 230,
        height: 520,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        opacity: op,
      }}
    >
      <div style={{ fontSize: 28, color: "#f472b6", letterSpacing: 4, textTransform: "uppercase" }}>
        o agente perguntou
      </div>
      <div style={{ marginTop: 28, fontSize: 44, lineHeight: 1.35, color: "#f8fafc", fontWeight: 600 }}>
        {"\u201C"}
        {text}
        {"\u201D"}
      </div>
    </div>
  );
};

export const Cena = (data: SceneData) => {
  const frame = useCurrentFrame();
  const tl = computeTimeline(data);
  const layout = computeLayout(data);
  const t = frame - tl.stepsEnd;
  // pôster: o grafo se expande e centraliza na área livre; o código sai
  const poster = interpolate(t, [0, 24], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  const expand = interpolate(t, [0, 24], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  const graphW = W - 60 - GRAPH_LEFT;
  const graphH = layout.panels[0]?.h ?? 1;
  const fit = Math.min(1800 / graphW, 640 / graphH);
  const scale = 1 + (fit - 1) * expand;
  const dx = (60 + (1800 - graphW * fit) / 2 - GRAPH_LEFT) * expand;
  const originY = STAGE_TOP + 5;
  return (
    <AbsoluteFill
      style={{
        width: W,
        height: H,
        fontFamily: SANS,
        background:
          "radial-gradient(1200px 700px at 30% 0%, #131c33 0%, #0a0f1d 55%, #070a14 100%)",
      }}
    >
      <Header data={data} />
      <div style={{ position: "absolute", inset: 0, opacity: 1 - poster, translate: `${-80 * poster}px 0px` }}>
        <CodePanel tl={tl} data={data} />
      </div>
      <div
        style={{
          position: "absolute",
          inset: 0,
          transformOrigin: `${GRAPH_LEFT}px ${originY}px`,
          transform: `translate(${dx}px, 0px) scale(${scale})`,
        }}
      >
        <Panels layout={layout} />
        <Edges data={data} tl={tl} layout={layout} />
        <Nodes data={data} tl={tl} layout={layout} />
        <Spark data={data} tl={tl} layout={layout} />
      </div>
      <PhaseBar steps={data.steps} tl={tl} />
      {t >= 0 ? <Summary data={data} t={t} /> : null}
      {t >= 0 && data.nodes.length === 0 && data.question ? (
        <QuestionCard text={data.question} t={t} />
      ) : null}
      {data.prompt ? <Intro prompt={data.prompt} tl={tl} /> : null}
    </AbsoluteFill>
  );
};

export const calculateCenaMetadata = ({ props }: { props: SceneData }) => ({
  durationInFrames: computeTimeline(props).total,
  fps: FPS,
});
