export function getBasePath(): string {
  const raw = (process.env.NEXT_PUBLIC_BASE_PATH || "").trim();
  if (!raw || raw === "/") {
    return "";
  }
  const clean = raw.replace(/\/+$/, "");
  return clean.startsWith("/") ? clean : `/${clean}`;
}

export function withBasePath(path: string): string {
  const base = getBasePath();
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return `${base}${normalized}`;
}
