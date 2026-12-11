import { DEFAULT_SIGNATURE_SELECTION } from "../domain/types";

type Props = {
  selection?: string;
  previewDataUrl?: string;
  uploadingPreview: boolean;
  defaultLoading: boolean;
  savedSignatureLoading: boolean;
  uploading: boolean;
  defaultError: string;
  assetError: string;
  uploadError: string;
  onUpload: (file: File) => Promise<void>;
  onRestoreDefault: () => void;
};

export function DigitalSignatureSection({
  selection,
  previewDataUrl,
  uploadingPreview,
  defaultLoading,
  savedSignatureLoading,
  uploading,
  defaultError,
  assetError,
  uploadError,
  onUpload,
  onRestoreDefault
}: Props) {
  const defaultSelected = selection === DEFAULT_SIGNATURE_SELECTION && !uploadingPreview;
  const hasSelection = typeof selection === "string";

  return (
    <section className="digital-signature-section" aria-label="Digital Signature">
      <h3>Digital Signature</h3>
      <p className="digital-signature-note">
        The default General Quotation signature is selected for new quotations. A custom signature applies only to this quotation.
      </p>
      <div className="digital-signature-actions">
        <div className="digital-signature-upload-control">
          <span>UPLOAD DIFFERENT SIGNATURE (OPTIONAL)</span>
          <label className="button digital-signature-upload">
            Choose File
            <input
              type="file"
              accept="image/png,image/jpeg"
              aria-label="Upload different signature (optional)"
              disabled={uploading}
              onChange={async (event) => {
                const input = event.currentTarget;
                const file = input.files?.[0];
                if (!file) return;
                try {
                  await onUpload(file);
                } finally {
                  input.value = "";
                }
              }}
            />
          </label>
        </div>
        <button
          type="button"
          className="button"
          disabled={uploading || selection === DEFAULT_SIGNATURE_SELECTION}
          onClick={onRestoreDefault}
        >
          Restore Default
        </button>
      </div>
      <div className="digital-signature-preview">
        {previewDataUrl ? (
          <img
            src={previewDataUrl}
            alt={defaultSelected ? "Default authorized signature" : "Custom authorized signature"}
          />
        ) : defaultSelected ? (
          <span>{defaultLoading ? "Loading default signature preview..." : "Default signature preview unavailable."}</span>
        ) : selection?.startsWith("custom:") ? (
          <span>{savedSignatureLoading ? "Loading saved signature..." : "Saved signature preview unavailable."}</span>
        ) : hasSelection ? (
          <span>Custom signature preview unavailable.</span>
        ) : (
          <span>No signature is saved for this quotation.</span>
        )}
        <p>
          {defaultSelected
            ? "Default signature selected automatically."
            : hasSelection || uploadingPreview
              ? "Custom signature selected for this quotation."
              : "This quotation remains unsigned until you choose a signature."}
        </p>
      </div>
      {defaultError ? <p className="digital-signature-error" role="alert">{defaultError}</p> : null}
      {assetError ? <p className="digital-signature-error" role="alert">{assetError}</p> : null}
      {uploadError ? <p className="digital-signature-error" role="alert">{uploadError}</p> : null}
    </section>
  );
}
