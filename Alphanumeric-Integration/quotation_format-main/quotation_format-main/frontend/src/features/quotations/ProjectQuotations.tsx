
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../../b2bSession";
import {
  ArrowLeft,
  ExternalLink,
  FileText,
  Link2,
  RefreshCw,
  Unlink,
} from "lucide-react";

import "./project-quotations.css";

const API_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8002";

type Quotation = {
  id: string;
  project_id?: number | null;
  status: string;
  updated_at: string;
  customer?: {
    name?: string;
    project?: string;
    quotation_number?: string;
  };
};

type Props = {
  projectId: number;
  projectName: string;
  onBack: () => void;
  onOpenQuotation: (id: string) => void;
};

function quotationNumber(item: Quotation): string {
  return (
    item.customer?.quotation_number?.trim() ||
    item.id.slice(0, 8).toUpperCase()
  );
}

export default function ProjectQuotations({
  projectId,
  projectName,
  onBack,
  onOpenQuotation,
}: Props) {
  const { getToken } = useAuth();

  const [linked, setLinked] = useState<Quotation[]>([]);
  const [available, setAvailable] = useState<Quotation[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const request = useCallback(
    async (path: string, method = "GET") => {
      const token = await getToken();

      if (!token) {
        throw new Error("Please sign in again.");
      }

      const response = await fetch(`${API_URL}${path}`, {
        method,
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        let message = `Request failed (${response.status})`;

        try {
          const result = await response.json();

          if (typeof result.detail === "string") {
            message = result.detail;
          }
        } catch {
          // Keep the HTTP error.
        }

        throw new Error(message);
      }

      if (response.status === 204) return null;

      return response.json();
    },
    [getToken],
  );

  const loadQuotations = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [projectRecords, allRecords] = await Promise.all([
        request(`/api/projects/${projectId}/quotations`),
        request("/api/inquiries"),
      ]);

      const projectList = projectRecords as Quotation[];
      const allList = allRecords as Quotation[];

      setLinked(projectList);

      setAvailable(
        allList.filter(
          (item) => item.project_id == null,
        ),
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load quotations.",
      );
    } finally {
      setLoading(false);
    }
  }, [projectId, request]);

  useEffect(() => {
    void loadQuotations();
  }, [loadQuotations]);

  async function linkQuotation() {
    if (!selectedId || saving) return;

    setSaving(true);
    setError("");
    setNotice("");

    try {
      await request(
        `/api/projects/${projectId}/quotations/${encodeURIComponent(selectedId)}`,
        "POST",
      );

      setSelectedId("");
      await loadQuotations();
      setNotice("Quotation linked successfully.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to link quotation.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function unlinkQuotation(id: string) {
    if (saving) return;

    setSaving(true);
    setError("");
    setNotice("");

    try {
      await request(
        `/api/projects/${projectId}/quotations/${encodeURIComponent(id)}`,
        "DELETE",
      );

      await loadQuotations();
      setNotice("Quotation unlinked successfully.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to unlink quotation.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="pq-page">
      <button
        type="button"
        className="pq-back"
        onClick={onBack}
      >
        <ArrowLeft size={16} />
        Back to project
      </button>

      <div className="pq-heading">
        <div>
          <h2>Project Quotations</h2>
          <p>{projectName}</p>
        </div>

        <button
          type="button"
          className="pq-secondary"
          onClick={() => void loadQuotations()}
          disabled={loading || saving}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {error && (
        <p className="pq-error" role="alert">
          {error}
        </p>
      )}

      {notice && (
        <p className="pq-notice" role="status">
          {notice}
        </p>
      )}

      <div className="pq-stats">
        <div className="pq-stat pq-stat-blue">
          <span>Total linked</span>
          <strong>{loading ? "…" : linked.length}</strong>
        </div>

        <div className="pq-stat pq-stat-green">
          <span>Completed</span>
          <strong>
            {loading
              ? "…"
              : linked.filter(
                  (q) => q.status === "Completed",
                ).length}
          </strong>
        </div>

        <div className="pq-stat pq-stat-orange">
          <span>Pending</span>
          <strong>
            {loading
              ? "…"
              : linked.filter(
                  (q) => q.status === "Pending",
                ).length}
          </strong>
        </div>
      </div>

      <div className="pq-panel">
        <div className="pq-panel-title">
          <Link2 size={19} />
          <h3>Link Existing Quotation</h3>
        </div>

        <div className="pq-link-controls">
          <select
            aria-label="Select existing quotation"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            disabled={loading || saving}
          >
            <option value="">Select an unlinked quotation</option>

            {available.map((item) => (
              <option key={item.id} value={item.id}>
                {quotationNumber(item)}
                {" — "}
                {item.customer?.name || "Unnamed customer"}
              </option>
            ))}
          </select>

          <button
            type="button"
            className="pq-primary"
            onClick={() => void linkQuotation()}
            disabled={!selectedId || loading || saving}
          >
            <Link2 size={16} />
            {saving ? "Saving…" : "Link Quotation"}
          </button>
        </div>
      </div>

      <div className="pq-panel">
        <div className="pq-panel-title">
          <FileText size={19} />
          <h3>Linked Quotations ({linked.length})</h3>
        </div>

        {loading ? (
          <p className="pq-empty">Loading quotations…</p>
        ) : linked.length === 0 ? (
          <p className="pq-empty">
            No quotations are linked to this project.
          </p>
        ) : (
          <div className="pq-table-wrap">
            <table className="pq-table">
              <thead>
                <tr>
                  <th>Quotation Number</th>
                  <th>Customer</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {linked.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{quotationNumber(item)}</strong>
                    </td>

                    <td>
                      {item.customer?.name || "—"}
                    </td>

                    <td>
                      <span
                        className={`pq-status pq-status-${item.status.toLowerCase()}`}
                      >
                        {item.status}
                      </span>
                    </td>

                    <td>
                      <div className="pq-actions">
                        <button
                          type="button"
                          className="pq-secondary"
                          onClick={() =>
                            onOpenQuotation(item.id)
                          }
                        >
                          <ExternalLink size={15} />
                          Open
                        </button>

                        <button
                          type="button"
                          className="pq-unlink"
                          disabled={saving}
                          onClick={() =>
                            void unlinkQuotation(item.id)
                          }
                        >
                          <Unlink size={15} />
                          Unlink
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
