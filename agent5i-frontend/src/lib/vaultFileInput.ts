import type { UserFileListItem } from "@/app/services/userFiles";
import { deleteBlobNameFromItem } from "@/app/services/userFiles";

/** Matches `KnowledgeBaseFileTool` (Vault) `input_params[].name`. */
export const VAULT_FILE_INPUT_NAME = "file_name";

export function vaultFilePathsFromList(files: UserFileListItem[]): string[] {
  return files.map(deleteBlobNameFromItem);
}

/**
 * Fills `values` for the Vault file dropdown; preserves `input` when still valid.
 * Returns the same array reference when nothing changes (avoids update loops).
 */
export function mergeFileNameDropdownValues(inputParams: any[] | undefined, paths: string[]): any[] {
  const list = inputParams ?? [];
  const idx = list.findIndex((p) => p.name === VAULT_FILE_INPUT_NAME);
  if (idx === -1) return list;

  const param = list[idx];
  const existing = param.input;
  const preserved = typeof existing === "string" && paths.includes(existing) ? existing : "";
  const prevValues = param.values;
  const sameValues =
    Array.isArray(prevValues) &&
    prevValues.length === paths.length &&
    paths.every((p, i) => prevValues[i] === p);
  if (sameValues && param.input === preserved) {
    return list;
  }

  const next = [...list];
  next[idx] = { ...param, values: paths, input: preserved };
  return next;
}
