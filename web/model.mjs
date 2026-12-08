export const normalize = (s) => s.normalize("NFKC").trim().toUpperCase();
export const fold = (s) =>
  s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
export async function bucket(code) {
  const bytes = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(normalize(code)),
  );
  return new Uint8Array(bytes)[0].toString(16).padStart(2, "0");
}
export function match(rows, q, state, ids = null) {
  const keys =
    ids === null
      ? null
      : new Set(ids.filter((r) => r[0] === normalize(q)).map((r) => r[1]));
  const words = fold(q).trim().split(/\s+/);
  return rows.filter(([n, s, name, firm]) => {
    if (state && s !== state) return false;
    if (keys) return keys.has(n);
    if (/^\d+$/.test(q.trim())) return n === q.trim();
    const text = fold(n + " " + name + " " + firm);
    return words.every((w) => text.includes(w));
  });
}
