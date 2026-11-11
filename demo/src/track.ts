import { Easing, interpolate } from "remotion";

// Trilha de valores: cada chave leva ao valor `v` em `dur` frames a partir de `f`.
export type Key<T> = { f: number; dur: number; v: T };

const ease = Easing.inOut(Easing.cubic);

export const lerpTo = (a: number, b: number, frame: number, f: number, dur: number) =>
  a +
  (b - a) *
    interpolate(frame, [f, f + Math.max(1, dur)], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: ease,
    });

// Valor da trilha (chaves em ordem de `f`) em `frame`; antes da primeira chave vale `init`.
export const sampleTrack = (keys: Key<number>[], frame: number, init = 0): number => {
  let k = -1;
  for (let i = 0; i < keys.length; i++) if (frame >= keys[i].f) k = i;
  if (k < 0) return init;
  const prev = k > 0 ? keys[k - 1].v : init;
  return lerpTo(prev, keys[k].v, frame, keys[k].f, keys[k].dur);
};
