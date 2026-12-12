import { nanoid } from "nanoid";
import type { SpecGroup, SpecPair, SpecRow, TechnicalEntry } from "./types";

export function makeSpecPair(label = "", value = ""): SpecPair {
  return { id: nanoid(), label, value };
}

export function makeSpecRow(pairs: SpecPair[] = [makeSpecPair()]): SpecRow {
  return { id: nanoid(), pairs };
}

export function makeSpecGroup(title = "New group"): SpecGroup {
  return { id: nanoid(), title, rows: [makeSpecRow()] };
}

/** Insert at a particular position instead of always appending to the end. */
export function insertSpecRow(rows: SpecRow[], index: number, row = makeSpecRow()): SpecRow[] {
  const next = [...rows];
  next.splice(Math.max(0, Math.min(index, next.length)), 0, row);
  return next;
}

/** Each pair is two cells, so every row may contain 2, 4, 6 ... cells independently. */
export function insertSpecPair(pairs: SpecPair[], index: number, pair = makeSpecPair()): SpecPair[] {
  const next = [...pairs];
  next.splice(Math.max(0, Math.min(index, next.length)), 0, pair);
  return next;
}

/** Preserve all old specification values and consecutive category order when upgrading saved drafts. */
export function convertLegacySpecs(entries: TechnicalEntry[] = []): SpecGroup[] {
  const groups: SpecGroup[] = [];
  for (const entry of entries) {
    const category = entry.category?.trim() || "General";
    let group = groups[groups.length - 1];
    if (!group || group.title !== category) {
      group = { id: nanoid(), title: category, rows: [] };
      groups.push(group);
    }
    const pairs = [makeSpecPair(entry.label ?? "", [entry.value ?? "", entry.unit ?? ""].filter(Boolean).join(" "))];
    if (!entry.fullWidth && (entry.secondLabel || entry.secondValue)) {
      pairs.push(makeSpecPair(entry.secondLabel ?? "", entry.secondValue ?? ""));
    }
    group.rows.push(makeSpecRow(pairs));
  }
  return groups;
}

export function countSpecCells(row: SpecRow): number {
  return row.pairs.length * 2;
}
