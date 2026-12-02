/**
 * Lê todas as linhas de uma consulta, de 1 000 em 1 000. A API do Supabase devolve no máximo 1 000 linhas
 * por pedido; sem isso, listas maiores (o banco tem mais de 2 000 questões) ficam cortadas sem aviso.
 * `make` recria a consulta a cada página e precisa de uma ordem estável (`.order(...)`).
 * Em erro, devolve o que já leu, como faziam as consultas que ela substitui.
 */
type Page<T> = PromiseLike<{ data: T[] | null; error: unknown }>;

export const PAGE_ROWS = 1000;

export async function selectAll<T>(make: () => { range(from: number, to: number): Page<T> }): Promise<T[]> {
  const out: T[] = [];
  for (let from = 0; ; from += PAGE_ROWS) {
    const { data, error } = await make().range(from, from + PAGE_ROWS - 1);
    if (error || !data) return out;
    out.push(...data);
    if (data.length < PAGE_ROWS) return out;
  }
}
