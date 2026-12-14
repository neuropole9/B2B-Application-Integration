
import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { useAuth } from "../../b2bSession";
import {
  FileText,
  Plus,
  ArrowLeft,
  Pencil,
  RefreshCw,
} from "lucide-react";

import LightingQuotationBuilder from "./LightingQuotationBuilder";
import type { LightingQuotation } from "./types";

import {
  createLightingQuotation,
  listLightingQuotations,
  updateLightingQuotation,
  exportLightingPdf,
  type LightingRecord,
} from "./api";

type Props = {
  mode: "list" | "create";
  onNavigate: (path: string) => void;
  onBackHandlerChange?: (handler: (() => void) | null) => void;
};

const buttonStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: 8,
  padding: "11px 17px",
  borderRadius: 9,
  fontWeight: 600,
  cursor: "pointer",
} as const;

export default function LightingWorkspace({
  mode,
  onNavigate,
  onBackHandlerChange,
}: Props) {
  const { getToken } = useAuth();

  const [records, setRecords] = useState<LightingRecord[]>([]);
  const [editing, setEditing] = useState<LightingRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [editorSession, setEditorSession] = useState(0);

  // Current saved quotation identity.
  // The first POST sets this ID immediately when it resolves.
  const activeQuotationId = useRef<string | null>(null);

  // Ensures POST / PUT operations never run concurrently.
  const saveQueueRef = useRef<Promise<void>>(
    Promise.resolve()
  );

  // Prevents an old save from modifying a new editing session.
  const sessionRef = useRef(0);

  const beginSession = useCallback(() => {
    sessionRef.current += 1;
    saveQueueRef.current = Promise.resolve();
    setEditorSession(sessionRef.current);
  }, []);

  const openCategories = () => {
    onNavigate("/quotations");
  };

  const openBuilder = () => {
    beginSession();
    activeQuotationId.current = null;
    setEditing(null);
    setError("");
    onNavigate("/quotations/lighting/new");
  };

  // ==========================================================
  // LOAD QUOTATIONS
  // ==========================================================

  const loadRecords = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const result = await listLightingQuotations(getToken);
      setRecords(result);
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Unable to load Lighting quotations."
      );
    } finally {
      setLoading(false);
    }
  }, [getToken]);

  useEffect(() => {
    if (mode !== "list") return;
    void loadRecords();
  }, [mode, loadRecords]);

  // ==========================================================
  // SERIALIZED CREATE / UPDATE
  // ==========================================================

  const saveQuotation = useCallback(
    (quotation: LightingQuotation): Promise<void> => {
      const requestedSession = sessionRef.current;

      const operation = async (): Promise<void> => {
        // A queued save from a previous editor session
        // must never modify the current quotation.
        if (requestedSession !== sessionRef.current) {
          return;
        }

        const quotationId = activeQuotationId.current;

        try {
          let saved: LightingRecord;

          if (quotationId) {
            saved = await updateLightingQuotation(
              quotationId,
              quotation,
              getToken
            );
          } else {
            saved = await createLightingQuotation(
              quotation,
              getToken
            );
          }

          if (requestedSession !== sessionRef.current) {
            return;
          }

          if (!saved.id) {
            throw new Error(
              "Server did not return the saved quotation ID."
            );
          }

          // Every subsequent save uses PUT with this ID.
          activeQuotationId.current = saved.id;

          // This changes the record without remounting the
          // builder because editorSession stays unchanged.
          setEditing(saved);
          setError("");
        } catch (reason) {
          if (requestedSession === sessionRef.current) {
            setError(
              reason instanceof Error
                ? reason.message
                : "Unable to save Lighting quotation."
            );
          }

          throw reason;
        }
      };

      // Recovery from a failed operation is important:
      // a failed save must not permanently block the queue.
      const next = saveQueueRef.current.then(
        operation,
        operation
      );

      saveQueueRef.current = next.then(
        () => undefined,
        () => undefined
      );

      return next;
    },
    [getToken]
  );

  // ==========================================================
  // PDF PREVIEW AND DOWNLOAD
  // ==========================================================

  const previewPdf = useCallback(
    async (quotation: LightingQuotation): Promise<void> => {
      await exportLightingPdf(
        quotation,
        getToken,
        false
      );
    },
    [getToken]
  );

  const downloadPdf = useCallback(
    async (quotation: LightingQuotation): Promise<void> => {
      await exportLightingPdf(
        quotation,
        getToken,
        true
      );
    },
    [getToken]
  );

  // ==========================================================
  // OPEN RECORD FOR EDITING
  // ==========================================================

  const editQuotation = (record: LightingRecord) => {
    beginSession();
    activeQuotationId.current = record.id;
    setEditing(record);
    setError("");
  };

  // ==========================================================
  // RETURN TO RECORDS
  // ==========================================================

  const openRecords = useCallback(() => {
    beginSession();
    activeQuotationId.current = null;
    setEditing(null);
    setError("");

    if (mode === "create") {
      onNavigate("/quotations/lighting");
    } else {
      void loadRecords();
    }
  }, [beginSession, loadRecords, mode, onNavigate]);

  useEffect(() => {
    onBackHandlerChange?.(
      mode === "create" || editing ? openRecords : null,
    );
    return () => onBackHandlerChange?.(null);
  }, [editing, mode, onBackHandlerChange, openRecords]);

  // ==========================================================
  // BUILDER
  // ==========================================================

  if (mode === "create" || editing) {
    return (
      <div>
        {error && (
          <div
            role="alert"
            style={{
              padding: 14,
              marginBottom: 16,
              color: "#be123c",
              background: "#fff1f2",
              borderRadius: 9,
            }}
          >
            {error}
          </div>
        )}

        <LightingQuotationBuilder
          key={editorSession}
          initialQuotation={editing ?? undefined}
          onBack={openRecords}
          onSave={saveQuotation}
          onPreview={previewPdf}
          onDownload={downloadPdf}
        />
      </div>
    );
  }

  // ==========================================================
  // STATISTICS
  // ==========================================================

  const stats = [
    {
      label: "Total Quotations",
      value: records.length,
    },
    {
      label: "Draft",
      value: records.filter(
        (record) => record.status === "Draft"
      ).length,
    },
    {
      label: "Pending",
      value: records.filter(
        (record) => record.status === "Pending"
      ).length,
    },
    {
      label: "Completed",
      value: records.filter(
        (record) => record.status === "Completed"
      ).length,
    },
  ];

  // ==========================================================
  // QUOTATION RECORDS
  // ==========================================================

  return (
    <div
      className="module-page"
      style={{
        display: "grid",
        gap: 22,
        maxWidth: 1250,
        margin: "0 auto",
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 16,
        }}
      >
        <div>
          <button
            type="button"
            className="secondary"
            onClick={openCategories}
            style={{ marginBottom: 15 }}
          >
            <ArrowLeft size={16} />
            Back to Categories
          </button>

          <h1 style={{ margin: 0 }}>
            Lighting Quotations
          </h1>
        </div>

        <button
          type="button"
          onClick={openBuilder}
          style={{
            ...buttonStyle,
            background: "#183f76",
            border: "1px solid #183f76",
            color: "#ffffff",
          }}
        >
          <Plus size={17} />
          Create Lighting Quotation
        </button>
      </div>

      {error && (
        <div
          role="alert"
          style={{
            padding: 15,
            color: "#be123c",
            background: "#fff1f2",
            borderRadius: 10,
          }}
        >
          {error}
        </div>
      )}

      <section
        className="module-stats"
        aria-label="Lighting quotation statistics"
      >
        {stats.map((item) => (
          <div key={item.label}>
            <span>{item.label}</span>
            <strong>
              {loading ? "—" : item.value}
            </strong>
          </div>
        ))}
      </section>

      <section
        className="panel"
        style={{
          background: "#ffffff",
          border: "1px solid #e2e8f0",
          borderRadius: 14,
          overflow: "hidden",
        }}
      >
        <div
          style={{
            padding: 22,
            borderBottom: "1px solid #e2e8f0",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <h2 style={{ margin: 0 }}>
            Lighting Quotation Records
          </h2>

          <button
            type="button"
            onClick={() => void loadRecords()}
            disabled={loading}
            style={{
              ...buttonStyle,
              background: "#ffffff",
              border: "1px solid #e2e8f0",
              color: "#183f76",
            }}
          >
            <RefreshCw size={16} />
            Refresh
          </button>
        </div>

        {loading ? (
          <p style={{ padding: 24 }}>
            Loading Lighting quotations...
          </p>
        ) : records.length === 0 ? (
          <div
            style={{
              padding: "55px 22px",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 12,
              textAlign: "center",
            }}
          >
            <FileText size={36} color="#183f76" />

            <h3 style={{ margin: 0 }}>
              {error
                ? "Unable to load records"
                : "No Lighting Quotations Yet"}
            </h3>

            <p
              style={{
                color: "#64748b",
                margin: 0,
              }}
            >
              {error
                ? "Check the error above and retry."
                : "Create your first Lighting quotation."}
            </p>

            <button
              type="button"
              onClick={openBuilder}
              style={{
                ...buttonStyle,
                marginTop: 10,
                background: "#183f76",
                border: 0,
                color: "#ffffff",
              }}
            >
              <Plus size={16} />
              Create Lighting Quotation
            </button>
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table
              style={{
                width: "100%",
                borderCollapse: "collapse",
                textAlign: "left",
              }}
            >
              <thead>
                <tr>
                  {[
                    "Quotation No.",
                    "Customer",
                    "Date",
                    "Products",
                    "Grand Total",
                    "Status",
                    "Action",
                  ].map((heading) => (
                    <th
                      key={heading}
                      style={{
                        padding: 15,
                        borderBottom:
                          "1px solid #e2e8f0",
                      }}
                    >
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {records.map((record) => (
                  <tr key={record.id}>
                    <td style={{ padding: 15 }}>
                      <strong>
                        {record.quotation_number}
                      </strong>
                    </td>

                    <td style={{ padding: 15 }}>
                      {record.customer.name}
                    </td>

                    <td style={{ padding: 15 }}>
                      {record.quotation_date}
                    </td>

                    <td style={{ padding: 15 }}>
                      {record.products.length}
                    </td>

                    <td style={{ padding: 15 }}>
                      ₹
                      {Number(
                        record.commercial.grand_total || 0
                      ).toLocaleString("en-IN", {
                        minimumFractionDigits: 2,
                        maximumFractionDigits: 2,
                      })}
                    </td>

                    <td style={{ padding: 15 }}>
                      {record.status}
                    </td>

                    <td style={{ padding: 15 }}>
                      <button
                        type="button"
                        onClick={() => editQuotation(record)}
                        style={{
                          ...buttonStyle,
                          color: "#183f76",
                          background: "#ffffff",
                          border: "1px solid #e2e8f0",
                        }}
                      >
                        <Pencil size={15} />
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
