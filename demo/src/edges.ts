// Redução transitiva: descarta a->b se b é alcançável de a por outro caminho.
export const reduceEdges = (edges: [string, string][]): [string, string][] => {
  const next = new Map<string, string[]>();
  for (const [a, b] of edges) next.set(a, [...(next.get(a) ?? []), b]);
  const reaches = (from: string, target: string): boolean => {
    const seen = new Set<string>();
    const stack = [from];
    while (stack.length > 0) {
      const cur = stack.pop() as string;
      for (const n of next.get(cur) ?? []) {
        if (n === target) return true;
        if (!seen.has(n)) {
          seen.add(n);
          stack.push(n);
        }
      }
    }
    return false;
  };
  return edges.filter(
    ([a, b]) => !(next.get(a) ?? []).some((c) => c !== b && reaches(c, b)),
  );
};
