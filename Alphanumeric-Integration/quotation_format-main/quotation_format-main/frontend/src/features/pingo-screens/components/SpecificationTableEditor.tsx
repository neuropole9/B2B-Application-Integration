import { ArrowDown, ArrowUp, ChevronDown, ChevronRight, Copy, Plus, Split, Trash2 } from "lucide-react";
import { useState } from "react";
import { nanoid } from "nanoid";
import type { SpecGroup, SpecRow, SpecPair } from "../domain/types";
import { countSpecCells, insertSpecPair, insertSpecRow, makeSpecGroup, makeSpecPair, makeSpecRow } from "../domain/specifications";

type Props = { groups: SpecGroup[]; onChange: (groups: SpecGroup[]) => void };

function move<T>(items: T[], index: number, delta: number): T[] {
  const to = index + delta;
  if (to < 0 || to >= items.length) return items;
  const copy = [...items];
  [copy[index], copy[to]] = [copy[to], copy[index]];
  return copy;
}

export function SpecificationTableEditor({ groups, onChange }: Props) {
  const [expandedGroups, setExpandedGroups] = useState<string[]>(() => groups.length ? [groups[0].id] : []);
  const toggleGroup = (id: string) => setExpandedGroups((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);
  const editGroup = (groupId: string, update: (group: SpecGroup) => SpecGroup) =>
    onChange(groups.map((group) => group.id === groupId ? update(group) : group));

  const editRow = (groupId: string, rowId: string, update: (row: SpecRow) => SpecRow) =>
    editGroup(groupId, (group) => ({ ...group, rows: group.rows.map((row) => row.id === rowId ? update(row) : row) }));

  const editPair = (groupId: string, rowId: string, pairId: string, patch: Partial<SpecPair>) =>
    editRow(groupId, rowId, (row) => ({ ...row, pairs: row.pairs.map((pair) => pair.id === pairId ? { ...pair, ...patch } : pair) }));

  return (
    <section className="spec-builder" aria-label="Technical specification table editor">
      <div className="spec-builder-intro">
        <div>
          <strong>Flexible technical specification tables</strong>
          <p>Each label and value form a <b>2-cell pair</b>. Add another pair to the same row for <b>4 cells</b>, or insert rows and pairs at any position. For readability, more than two pairs wrap to the next PDF line. Changes appear in the live preview.</p>
        </div>
        <button type="button" className="primary spec-add-group" onClick={() => { const group = makeSpecGroup(); onChange([...groups, group]); setExpandedGroups((current) => [...current, group.id]); }}>
          <Plus size={16} /> Add group
        </button>
      </div>
      {!groups.length && <div className="empty spec-empty">No specification groups yet. Select “Add group” to start.</div>}
      {groups.map((group, groupIndex) => (
        <div key={group.id} className="spec-group-card">
          <div className="spec-group-head">
            <div className="spec-group-identity">
              <button type="button" className="spec-expand" aria-expanded={expandedGroups.includes(group.id)} aria-label={`${expandedGroups.includes(group.id) ? "Collapse" : "Expand"} ${group.title}`} onClick={() => toggleGroup(group.id)}>
                {expandedGroups.includes(group.id) ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
              </button>
              <span className="spec-group-index">{String(groupIndex + 1).padStart(2, "0")}</span>
              <label>Specification group
                <input value={group.title} onChange={(event) => editGroup(group.id, (current) => ({ ...current, title: event.target.value }))} placeholder="e.g. Module, Cabinet, Screen" />
              </label>
            </div>
            <div className="spec-group-controls">
              <span className="spec-group-counter">{group.rows.length} {group.rows.length === 1 ? "row" : "rows"}</span>
              <button type="button" className="icon-text" title="Move group up" aria-label={`Move ${group.title} up`} disabled={groupIndex === 0} onClick={() => onChange(move(groups, groupIndex, -1))}><ArrowUp size={15} /></button>
              <button type="button" className="icon-text" title="Move group down" aria-label={`Move ${group.title} down`} disabled={groupIndex === groups.length - 1} onClick={() => onChange(move(groups, groupIndex, 1))}><ArrowDown size={15} /></button>
              <button type="button" className="icon-text danger" title="Remove group" aria-label={`Remove ${group.title}`} onClick={() => onChange(groups.filter((item) => item.id !== group.id))}><Trash2 size={15} /></button>
            </div>
          </div>
          {expandedGroups.includes(group.id) && <div className="spec-group-rows">
            {group.rows.map((row, rowIndex) => (
              <div className="spec-edit-row" key={row.id}>
                <div className="spec-row-head">
                  <div className="spec-row-title"><span className="spec-row-number">Row {rowIndex + 1}</span><span className="spec-cell-count">{countSpecCells(row)} cells · {row.pairs.length} {row.pairs.length === 1 ? "pair" : "pairs"}</span></div>
                  <div className="spec-row-tools">
                    <button type="button" onClick={() => editGroup(group.id, (current) => ({ ...current, rows: insertSpecRow(current.rows, rowIndex) }))}><Plus size={14} /> Row above</button>
                    <button type="button" onClick={() => editGroup(group.id, (current) => ({ ...current, rows: insertSpecRow(current.rows, rowIndex + 1) }))}><Plus size={14} /> Row below</button>
                    <button type="button" title="Duplicate row" aria-label="Duplicate row" onClick={() => editGroup(group.id, (current) => ({ ...current, rows: insertSpecRow(current.rows, rowIndex + 1, { id: nanoid(), pairs: row.pairs.map((pair) => ({ ...pair, id: nanoid() })) }) }))}><Copy size={14} /></button>
                    <button type="button" title="Move row up" aria-label="Move row up" disabled={rowIndex === 0} onClick={() => editGroup(group.id, (current) => ({ ...current, rows: move(current.rows, rowIndex, -1) }))}><ArrowUp size={14} /></button>
                    <button type="button" title="Move row down" aria-label="Move row down" disabled={rowIndex === group.rows.length - 1} onClick={() => editGroup(group.id, (current) => ({ ...current, rows: move(current.rows, rowIndex, 1) }))}><ArrowDown size={14} /></button>
                    <button type="button" title="Delete row" aria-label="Delete row" className="danger" onClick={() => editGroup(group.id, (current) => ({ ...current, rows: current.rows.filter((item) => item.id !== row.id) }))}><Trash2 size={14} /></button>
                  </div>
                </div>
                <div className="spec-pairs" style={{ gridTemplateColumns: `repeat(${Math.min(row.pairs.length, 2)}, minmax(0, 1fr))` }}>
                  {row.pairs.map((pair, pairIndex) => (
                    <div className="spec-pair" key={pair.id}>
                      <div className="spec-pair-head"><strong>Column pair {pairIndex + 1}</strong><span>Label + value</span></div>
                      <div className="spec-pair-fields">
                        <label>Specification label
                          <textarea rows={2} value={pair.label} onChange={(event) => editPair(group.id, row.id, pair.id, { label: event.target.value })} placeholder="e.g. Refresh frequency" />
                        </label>
                        <label>Technical value
                          <textarea rows={2} value={pair.value} onChange={(event) => editPair(group.id, row.id, pair.id, { value: event.target.value })} placeholder="e.g. ≥4,200 Hz" />
                        </label>
                      </div>
                      <div className="spec-pair-actions">
                        <button type="button" title="Insert a label/value pair to the left" onClick={() => editRow(group.id, row.id, (current) => ({ ...current, pairs: insertSpecPair(current.pairs, pairIndex) }))}><Plus size={13} /> Before</button>
                        <button type="button" title="Insert a label/value pair to the right" onClick={() => editRow(group.id, row.id, (current) => ({ ...current, pairs: insertSpecPair(current.pairs, pairIndex + 1) }))}><Split size={13} /> After</button>
                        <button type="button" title="Remove column pair" aria-label="Remove column pair" className="danger" disabled={row.pairs.length <= 1} onClick={() => editRow(group.id, row.id, (current) => ({ ...current, pairs: current.pairs.filter((item) => item.id !== pair.id) }))}><Trash2 size={13} /></button>
                      </div>
                    </div>
                  ))}
                </div>
                <div className="spec-row-footer">
                  <button type="button" onClick={() => editRow(group.id, row.id, (current) => ({ ...current, pairs: [...current.pairs, makeSpecPair()] }))}><Plus size={15} /> Add columns to this row (+2 cells)</button>
                </div>
              </div>
            ))}
            <button type="button" className="spec-add-row" onClick={() => editGroup(group.id, (current) => ({ ...current, rows: [...current.rows, makeSpecRow()] }))}><Plus size={16} /> Add new row to {group.title || "group"}</button>
          </div>}
        </div>
      ))}
    </section>
  );
}
