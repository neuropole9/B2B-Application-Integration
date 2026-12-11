import type { AppState, EditableSection, Quotation } from "../domain/types";
import { initialState, makeQuotation } from "../domain/defaults";
import { convertLegacySpecs } from "../domain/specifications";

const key = "alpha-quote-studio-state-v1";

export function loadState(): AppState {
  const raw = localStorage.getItem(key);
  if (!raw) return initialState();
  try {
    return migrateState(JSON.parse(raw) as AppState);
  } catch {
    return initialState();
  }
}

/** Upgrade in place without resetting customer or commercial data. Never recreate a deleted
 * section after the schema has been upgraded and autosaved. */
export function migrateState(state: AppState): AppState {
  const version = state.schemaVersion ?? 1;
  const preserveLegacySignature = (quotation: Quotation): Quotation => (
    quotation.signatureDataUrl !== undefined || !state.company.signatureDataUrl
      ? quotation
      : { ...quotation, signatureDataUrl: state.company.signatureDataUrl }
  );
  if (version >= 3) {
    return { ...state, ui: { hiddenEditorPanels: state.ui?.hiddenEditorPanels ?? [] } };
  }
  if (version >= 2) {
    return {
      ...state,
      schemaVersion: 3,
      ui: { hiddenEditorPanels: state.ui?.hiddenEditorPanels ?? [] },
      quotations: state.quotations.map(preserveLegacySignature)
    };
  }
  const templateSections = makeQuotation(state.customers[0]?.id).sections;
  const findTemplate = (id: string) => templateSections.find((item) => item.id === id)!;
  return {
    ...state,
    schemaVersion: 3,
    ui: { hiddenEditorPanels: state.ui?.hiddenEditorPanels ?? [] },
    quotations: state.quotations.map((quotation: Quotation) => {
      const oldSections = (quotation.sections ?? []).map((section): EditableSection => ({
        ...section,
        kind: section.kind ?? (section.tableGroups?.length ? "grouped" : "text"),
        entries: section.entries ?? [],
      })).sort((a, b) => a.order - b.order);
      // The PDF places product specification, module pictures and technical tables before terms.
      const missing = ["product-specification", "module-pictures", "technical-specification"]
        .filter((id) => !oldSections.some((section) => section.id === id))
        .map((id) => {
          const template = findTemplate(id);
          return id === "technical-specification"
            ? { ...template, specGroups: (quotation.technicalSpecs ?? []).length
              ? convertLegacySpecs(quotation.technicalSpecs)
              : template.specGroups }
            : template;
        });
      const termsIndex = oldSections.findIndex((section) => section.id === "terms");
      oldSections.splice(termsIndex >= 0 ? termsIndex : oldSections.length, 0, ...missing);
      return {
        ...preserveLegacySignature(quotation),
        technicalSpecs: [],
        sections: oldSections.map((section, index) => ({ ...section, order: index + 1 }))
      };
    })
  };
}

export function saveState(state: AppState): void {
  localStorage.setItem(key, JSON.stringify(state));
}

export function resetState(): AppState {
  const state = initialState();
  saveState(state);
  return state;
}
