/* A question of a table the app does not know (it was started again under the page): the table is made again under its id, of what it was opened of, and
   the question asked once more - whichever question it is. A headline without its ✓ was the conclusion's, asked before the answer had brought it back. */
import { call as send } from "../api";

export const isLost = (e: unknown): boolean => /no longer open/.test((e as Error).message);
let again: ((id: string) => Promise<void>) | null = null;
/** state.ts says how: it knows what each table was opened of. */
export const onLostTable = (f: (id: string) => Promise<void>): void => { again = f; };
const coming = new Map<string, Promise<void>>();

export async function call<T>(url: string, body?: unknown, ...rest: [method?: string, signal?: AbortSignal]): Promise<T> {
  try { return await send<T>(url, body, ...rest); } catch (e) {
    const id = (body as { id?: unknown } | undefined)?.id;
    if (!again || typeof id !== "string" || !isLost(e) || url.endsWith("/reopen")) throw e;
    let p = coming.get(id);
    if (!p) { p = again(id).finally(() => coming.delete(id)); coming.set(id, p); }
    try { await p; } catch { throw e; }
    return send<T>(url, body, ...rest);
  }
}
