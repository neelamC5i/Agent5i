export const TRY_ME_MAX_FILES = 5;

export const TRY_ME_ALLOWED_EXTENSIONS = [
  "png",
  "jpg",
  "jpeg",
  "webp",
  "gif",
  "svg",
  "pdf",
  "doc",
  "docx",
  "ppt",
  "pptx",
  "txt",
  "md",
  "csv",
  "tsv",
  "xlsx",
  "xls",
  "json",
] as const;

export type TryMeExtension = (typeof TRY_ME_ALLOWED_EXTENSIONS)[number];

const EXTENSION_SET = new Set<string>(TRY_ME_ALLOWED_EXTENSIONS);

/** Value for `<input accept="...">` */
export const TRY_ME_FILE_ACCEPT = TRY_ME_ALLOWED_EXTENSIONS.map(
  (ext) => `.${ext}`,
).join(",");

export function fileExtension(name: string): string {
  const base = name.split(/[/\\]/).pop() ?? name;
  const idx = base.lastIndexOf(".");
  if (idx < 0) return "";
  return base.slice(idx + 1).toLowerCase();
}

export function validateTryMeFile(file: File): string | null {
  const ext = fileExtension(file.name);
  if (!ext || !EXTENSION_SET.has(ext)) {
    return `File type ".${ext || "?"}" is not supported. Allowed: ${TRY_ME_ALLOWED_EXTENSIONS.join(", ")}`;
  }
  return null;
}

export function dedupeFiles(files: File[]): File[] {
  const seen = new Set<string>();
  const out: File[] = [];
  for (const f of files) {
    const key = `${f.name}:${f.size}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(f);
  }
  return out;
}
