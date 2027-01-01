/** How much work `f` does: every step of the language's own that it takes (a look into a Map or a Set, a word cut, a pattern tried), one that goes
 *  through a list by as many as the list holds. The same on every machine and however busy it is, so a test can say "twice the names, twice the work"
 *  where a time in milliseconds said how fast the machine was. A bare `for (;;)` over numbers is not seen, what it reads is. */
export function workOf(f: () => void): number {
  let n = 0;
  const undo: (() => void)[] = [];
  const count = (proto: object, keys: (string | symbol)[], size: (self: unknown) => number) => {
    for (const k of keys) {
      const was = Object.getOwnPropertyDescriptor(proto, k)!, own = was.value as (...a: unknown[]) => unknown;
      undo.push(() => Object.defineProperty(proto, k, was));
      Object.defineProperty(proto, k, { ...was, value: function (this: unknown, ...a: unknown[]) { n += size(this); return own.apply(this, a); } });
    }
  };
  const one = () => 1, length = (x: unknown) => 1 + (x as unknown[]).length, size = (x: unknown) => 1 + (x as Set<unknown>).size;
  count(String.prototype, ["split", "slice", "replace", "replaceAll", "toLowerCase", "startsWith", "endsWith", "indexOf", "lastIndexOf", "includes", "trim", "search"], one);
  count(RegExp.prototype, ["exec", "test"], one);
  count(Map.prototype, ["get", "has", "set"], one);
  count(Set.prototype, ["has", "add"], one);
  count(Map.prototype, ["values", "keys", "entries", "forEach", Symbol.iterator], size);
  count(Set.prototype, ["values", "forEach", Symbol.iterator], size);
  count(Array.prototype, ["find", "findIndex", "filter", "some", "every", "map", "flatMap", "forEach", "includes", "indexOf", "join", "sort", "reduce", Symbol.iterator], length);
  try { f(); } finally { while (undo.length) undo.pop()!(); }
  return n;
}
