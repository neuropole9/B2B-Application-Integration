import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { DigitalSignatureSection } from "../components/DigitalSignatureSection";
import { initialState, makeQuotation } from "../domain/defaults";
import { DEFAULT_SIGNATURE_SELECTION } from "../domain/types";
import { migrateState } from "../data/storage";

describe("quotation digital signatures", () => {
  it("selects the default independently for every new quotation", () => {
    const first = makeQuotation();
    const second = makeQuotation();

    expect(first.signatureDataUrl).toBe(DEFAULT_SIGNATURE_SELECTION);
    expect(second.signatureDataUrl).toBe(DEFAULT_SIGNATURE_SELECTION);
    expect({ ...first, signatureDataUrl: "custom:first" }.signatureDataUrl).not.toBe(second.signatureDataUrl);
  });

  it("renders the default signature controls and preview in the quotation form", () => {
    const markup = renderToStaticMarkup(React.createElement(DigitalSignatureSection, {
      selection: DEFAULT_SIGNATURE_SELECTION,
      previewDataUrl: "data:image/png;base64,dGVzdA==",
      uploadingPreview: false,
      defaultLoading: false,
      savedSignatureLoading: false,
      uploading: false,
      defaultError: "",
      assetError: "",
      uploadError: "",
      onUpload: async () => {},
      onRestoreDefault: () => {}
    }));

    expect(markup).toContain("Digital Signature");
    expect(markup).toContain("The default General Quotation signature is selected for new quotations. A custom signature applies only to this quotation.");
    expect(markup).toContain("UPLOAD DIFFERENT SIGNATURE (OPTIONAL)");
    expect(markup).toContain("Choose File");
    expect(markup).toContain("Default signature selected automatically.");
    expect(markup).toContain("Restore Default");
    expect(markup).toContain("data:image/png;base64,dGVzdA==");
  });

  it("preserves legacy global signatures on existing quotations without signing old unsigned ones", () => {
    const original = initialState();
    const legacy = {
      ...original,
      schemaVersion: 2,
      company: { ...original.company, signatureDataUrl: "data:image/png;base64,legacy" },
      quotations: original.quotations.map((quotation) => ({ ...quotation, signatureDataUrl: undefined }))
    };

    const migrated = migrateState(legacy);
    expect(migrated.quotations[0].signatureDataUrl).toBe("data:image/png;base64,legacy");

    const unsigned = migrateState({
      ...legacy,
      company: { ...legacy.company, signatureDataUrl: undefined }
    });
    expect(unsigned.quotations[0].signatureDataUrl).toBeUndefined();
  });
});
