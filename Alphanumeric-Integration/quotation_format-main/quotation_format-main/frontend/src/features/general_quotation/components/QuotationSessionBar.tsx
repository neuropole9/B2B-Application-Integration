
interface QuotationSessionBarProps {
  isAdmin: boolean;
  onBackToDashboard?: () => void;
}

export default function QuotationSessionBar({
  onBackToDashboard,
}: QuotationSessionBarProps) {
  return (
    <div
      style={{
        minHeight: "48px",
        padding: "0 24px",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        background: "#f8fafc",
        borderBottom: "1px solid #e5e7eb",
      }}
    >
      <button
        type="button"
        onClick={onBackToDashboard}
        style={{
          padding: "8px 12px",
          border: "1px solid #d1d5db",
          background: "#ffffff",
          color: "#111827",
          cursor: "pointer",
        }}
      >
        ← Back to Quotations
      </button>

      <strong>General Quotation</strong>
    </div>
  );
}
