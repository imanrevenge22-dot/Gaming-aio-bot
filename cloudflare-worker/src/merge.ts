type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const same = (a: unknown, b: unknown): boolean => {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => same(x, b[i]));
  if (isObj(a) && isObj(b)) return Object.keys(a).length === Object.keys(b).length && Object.keys(a).every(k => k in b && same(a[k], b[k]));
  return false;
};
export function mergeState(base: any, mine: any, theirs: any, key = ""): any {
  if (theirs === undefined) return mine;
  if (same(base, mine)) return theirs;
  if (same(base, theirs)) return mine;
  if (key === "posted_news_links" && Array.isArray(mine) && Array.isArray(theirs)) return [...new Set([...theirs, ...mine])].slice(-1000);
  if (isObj(mine) && isObj(theirs)) {
    const b: Obj = isObj(base) ? base : {};
    const out: Obj = {};
    for (const k of new Set([...Object.keys(theirs), ...Object.keys(mine)])) {
      if (k in b && (!(k in mine) || !(k in theirs))) continue; // deleted on one side
      out[k] = !(k in mine) ? theirs[k] : !(k in theirs) ? mine[k] : mergeState(b[k], mine[k], theirs[k], k);
    }
    return out;
  }
  return mine;
}
