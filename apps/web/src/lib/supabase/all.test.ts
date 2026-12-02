import { describe, expect, it } from "vitest";
import { PAGE_ROWS, selectAll } from "./all";

/** Consulta falsa sobre `n` linhas, que respeita o corte de 1 000 por pedido como a API. */
const fake = (n: number, failAt?: number) => {
  const calls: [number, number][] = [];
  const make = () => ({
    range: (from: number, to: number) => {
      calls.push([from, to]);
      if (failAt !== undefined && from >= failAt) return Promise.resolve({ data: null, error: new Error("x") });
      const rows = Array.from({ length: Math.max(0, Math.min(n, to + 1) - from) }, (_, i) => from + i);
      return Promise.resolve({ data: rows, error: null });
    },
  });
  return { make, calls };
};

describe("selectAll", () => {
  it("junta todas as páginas de uma lista maior que o limite da API", async () => {
    const { make, calls } = fake(2465);
    const rows = await selectAll(make);
    expect(rows).toHaveLength(2465);
    expect(rows[2464]).toBe(2464);
    expect(calls).toEqual([[0, 999], [1000, 1999], [2000, 2999]]);
  });

  it("pede mais uma página quando a última vem cheia", async () => {
    const { make, calls } = fake(PAGE_ROWS);
    expect(await selectAll(make)).toHaveLength(PAGE_ROWS);
    expect(calls).toHaveLength(2);
  });

  it("em erro devolve o que já leu", async () => {
    const { make } = fake(2465, 1000);
    expect(await selectAll(make)).toHaveLength(1000);
  });
});
