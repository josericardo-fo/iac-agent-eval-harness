export type StepKind =
  | "think"
  | "read"
  | "write"
  | "plan"
  | "apply"
  | "verify"
  | "error"
  | "ask"
  | "done";

export type GroupId = "rede" | "dados" | "computacao" | "identidade" | "outros";

export type Step = {
  t: number;
  kind: StepKind;
  caption: string;
  script?: string;
  // comando curto e até 2 linhas de resultado, para o terminal do vídeo
  command?: string;
  summary?: string[];
  // só em `write`: arquivo, conteúdo logo após o passo e linhas (1-based) alteradas
  file?: string;
  code?: string;
  changed?: number[];
};

export type GraphNode = {
  id: string;
  type: string;
  group: GroupId;
  wave: number;
};

// Formato gerado por `iac-harness demo-timeline` (usado direto como props).
export type SceneData = {
  scene: string;
  target: string;
  model: string;
  condition: string;
  task_id: string;
  mutated: boolean;
  verified: boolean;
  asked: boolean;
  steps: Step[];
  nodes: GraphNode[];
  edges: [string, string][];
  code?: { file: string; text: string };
  question?: string;
  title?: string;
  prompt?: string;
};
