
import InquiryWorkspace from "../features/quotations/InquiryWorkspace";
import LightingWorkspace from "../features/lighting_quotation/LightingWorkspace";
import GeneralWorkspace from "../features/general_quotation/GeneralWorkspace";
import InvoiceWorkspace from "../features/invoice/InvoiceWorkspace";
import OriginalPingoScreensFrame from "../features/pingo-screens/OriginalPingoScreensFrame";
import PurchaseOrderModule from "../features/purchase_order/PurchaseOrderModule";
import "../features/quotations/quotation.css";
import { resolveGlobalBackAction } from "./globalBackNavigation";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { useAuth, useUser } from "@clerk/react";
import ProfileMenu from "../components/ProfileMenu";

import {
  FolderKanban,
  FileText,
  Flag,
  Settings,
  Menu,
  Plus,
  RefreshCw,
  CalendarCheck,
  Activity,
  ChevronRight,
  ChevronDown,
  ArrowUp,
  ArrowDown,
  ArrowLeft,
  RotateCcw,
  ShoppingCart,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

// --------------------------------------------------
// Types
// --------------------------------------------------

type User = {
  id: number;
  clerk_user_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
};

type UsersResponse = {
  users: User[];
  total: number;
};

type Role = "admin" | "employee";

type ProjectStage =
  | "customer_acquisition"
  | "pending"
  | "in_progress"
  | "follow_up"
  | "completed";

type ProjectMember = {
  id: number;
  full_name: string;
  role: string;
  is_active: boolean;
};

type ProjectColumnType =
  | "serial"
  | "text"
  | "textarea"
  | "number"
  | "currency"
  | "date"
  | "select"
  | "employee";

type ProjectColumn = {
  id: string;
  label: string;
  type: ProjectColumnType;
  options: string[];
  visible: boolean;
  active: boolean;
  required: boolean;
};

type Project = {
  id: number;
  name: string;
  location: string;
  project_manager_id: number;
  project_manager_name: string | null;
  stage: ProjectStage;
  completion_percentage: number;
  created_by: number;
  created_at: string | null;
  completed_at?: string | null;
  field_values?: Record<string, string>;
  members: ProjectMember[];
};

type ProjectsResponse = {
  projects: Project[];
  columns: ProjectColumn[];
  total: number;
};

type TaskPriority = "low" | "medium" | "high" | "urgent";
type TaskStatus = "pending" | "in_progress" | "completed";

type Task = {
  id: number;
  project_id: number;
  title: string;
  description: string;
  assigned_to: number;
  assigned_to_name: string | null;
  created_by: number;
  priority: TaskPriority;
  status: TaskStatus;
  progress_percentage: number;
  due_date: string | null;
  last_progress_at: string | null;
  created_at: string | null;
};

type TaskUpdate = {
  id: number;
  task_id: number;
  updated_by: number;
  updated_by_name: string | null;
  progress_percentage: number;
  note: string;
  created_at: string | null;
};

type MenuItem = {
  name: string;
  icon: LucideIcon;
};

type Screen =
  | "Dashboard"
  | "Projects"
  | "Project Details"
  | "Project Tasks"
  | "Project Quotations"
  | "Employees"
  | "Attendance"
  | "Quotations"
  | "Pingo Screens"
  | "Purchase Order"
  | "Messages"
  | "Reports"
  | "Settings";

type QuotationView =
  import("../features/quotations/InquiryWorkspace").QuotationView;

type QuotationNavItem =
  import("../features/quotations/InquiryWorkspace").QuotationNavItem;

// --------------------------------------------------
// Constants
// --------------------------------------------------

const API_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8002"
).replace(/\/$/, "");

const DEFAULT_STATUSES = [
  "Quotation Preparation",
  "Quotation Pending",
  "Quotation Completed",
  "Ongoing",
  "Request Catalog",
  "Completed",
];

const DEFAULT_COLUMNS: ProjectColumn[] = [
  {
    id: "serial_number",
    label: "S.No",
    type: "serial",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "project_name",
    label: "Project Name",
    type: "text",
    options: [],
    visible: true,
    active: true,
    required: true,
  },
  {
    id: "company_name",
    label: "Company Name",
    type: "text",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "person_name",
    label: "Person Name",
    type: "text",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "project_type",
    label: "Project Type",
    type: "text",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "location",
    label: "Location",
    type: "text",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "coordinator",
    label: "Coordinator",
    type: "employee",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "assignee",
    label: "Assignee",
    type: "employee",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "value",
    label: "Value",
    type: "currency",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "status",
    label: "Status",
    type: "select",
    options: [...DEFAULT_STATUSES],
    visible: true,
    active: true,
    required: false,
  },
  {
    id: "remarks",
    label: "Remarks",
    type: "textarea",
    options: [],
    visible: true,
    active: true,
    required: false,
  },
];

const COLUMN_TYPES: {
  value: ProjectColumnType;
  label: string;
}[] = [
  { value: "text", label: "Text" },
  { value: "textarea", label: "Remarks / Long Text" },
  { value: "number", label: "Number" },
  { value: "currency", label: "Currency (INR)" },
  { value: "date", label: "Date" },
  { value: "select", label: "Dropdown" },
  { value: "employee", label: "Employee Selection" },
];

const ROLES: {
  value: Role;
  label: string;
}[] = [
  { value: "employee", label: "Employee" },
  { value: "admin", label: "Admin" },
];

const MENU: MenuItem[] = [
  { name: "Quotations", icon: FileText },
];

const WORK_START_HOUR = 9;
const WORK_END_HOUR = 18;
const WORKING_DAYS = new Set([1, 2, 3, 4, 5]);
const TWO_HOURS_MS = 2 * 60 * 60 * 1000;

const STAGE_LABELS: Record<ProjectStage, string> = {
  customer_acquisition: "Customer Acquisition",
  pending: "Pending",
  in_progress: "In Progress",
  follow_up: "Follow-up",
  completed: "Completed",
};

const STAGE_TO_DEFAULT_STATUS: Record<
  ProjectStage,
  string
> = {
  customer_acquisition: "Quotation Preparation",
  pending: "Quotation Pending",
  in_progress: "Ongoing",
  follow_up: "Request Catalog",
  completed: "Completed",
};

// --------------------------------------------------
// Helpers
// --------------------------------------------------

const cloneColumns = (
  columns: ProjectColumn[],
): ProjectColumn[] =>
  columns.map((column) => ({
    ...column,
    options: [...column.options],
  }));

function getWorkingTimeMs(
  start: Date,
  end: Date,
): number {
  if (end.getTime() <= start.getTime()) return 0;

  let total = 0;
  const day = new Date(start);
  day.setHours(0, 0, 0, 0);

  while (day.getTime() < end.getTime()) {
    if (WORKING_DAYS.has(day.getDay())) {
      const workStart = new Date(day);
      workStart.setHours(WORK_START_HOUR, 0, 0, 0);

      const workEnd = new Date(day);
      workEnd.setHours(WORK_END_HOUR, 0, 0, 0);

      total += Math.max(
        0,
        Math.min(end.getTime(), workEnd.getTime()) -
          Math.max(start.getTime(), workStart.getTime()),
      );
    }

    day.setDate(day.getDate() + 1);
  }

  return total;
}

function isTaskOverdue(
  task: {
    status: string;
    created_at: string | null;
    last_progress_at: string | null;
  },
  now: number,
): boolean {
  if (task.status === "completed") return false;

  const lastActivity =
    task.last_progress_at || task.created_at;

  if (!lastActivity) return false;

  const startedAt = new Date(lastActivity);

  if (!Number.isFinite(startedAt.getTime())) {
    return false;
  }

  return (
    getWorkingTimeMs(startedAt, new Date(now)) >=
    TWO_HOURS_MS
  );
}

function taskStatusLabel(
  status: TaskStatus,
): string {
  return {
    pending: "Pending",
    in_progress: "In Progress",
    completed: "Completed",
  }[status];
}

function formatTaskDate(
  date: string | null,
): string {
  return date
    ? new Date(date).toLocaleString()
    : "—";
}

function dateToLocalInput(
  date: string | null,
): string {
  if (!date) return "";

  const value = new Date(date);

  if (Number.isNaN(value.getTime())) {
    return "";
  }

  const local = new Date(
    value.getTime() -
      value.getTimezoneOffset() * 60000,
  );

  return local.toISOString().slice(0, 16);
}

function routeFromPath(
  path: string,
): {
  page: Screen;
  projectId: number | null;
} {
  const match = path.match(
    /^\/projects\/(\d+)(\/tasks|\/quotations)?\/?$/,
  );

  if (match) {
    return {
      page:
        match[2] === "/tasks"
          ? "Project Tasks"
          : match[2] === "/quotations"
            ? "Project Quotations"
            : "Project Details",
      projectId: Number(match[1]),
    };
  }

  if (path === "/projects") {
    return {
      page: "Projects",
      projectId: null,
    };
  }

  if (path === "/employees") {
    return {
      page: "Employees",
      projectId: null,
    };
  }

  if (path === "/attendance") {
    return {
      page: "Attendance",
      projectId: null,
    };
  }

  if (
    path === "/quotations" ||
    path === "/quotations/new" ||
    path === "/quotations/new/automation" ||
    /^\/quotations\/general\/?$/.test(path) ||
    /^\/quotations\/lighting(?:\/new)?\/?$/.test(path) ||
    /^\/quotations\/invoice(?:\/.*)?\/?$/.test(path) ||
    /^\/quotations\/[^/]+(?:\/edit)?$/.test(path)
  ) {
    return {
      page: "Quotations",
      projectId: null,
    };
  }

  if (path === "/messages") {
    return {
      page: "Messages",
      projectId: null,
    };
  }

  if (path === "/reports") {
    return {
      page: "Reports",
      projectId: null,
    };
  }

  if (path === "/settings") {
    return {
      page: "Settings",
      projectId: null,
    };
  }

  if (path === "/pingo-screens") {
    return {
      page: "Pingo Screens",
      projectId: null,
    };
  }

  if (path === "/purchase-orders") {
    return {
      page: "Purchase Order",
      projectId: null,
    };
  }

  return {
    page: "Quotations",
    projectId: null,
  };
}

function screenPath(screen: Screen): string {
  return screen === "Dashboard"
    ? "/"
    : screen === "Pingo Screens"
      ? "/pingo-screens"
    : `/${screen.toLowerCase()}`;
}

function projectIdFromCreateUrl(
  url: string,
): number | null {
  const parsed = new URL(
    url,
    window.location.origin,
  );

  if (parsed.pathname !== "/quotations/new") {
    return null;
  }

  const raw = parsed.searchParams.get("project_id");

  if (!raw || !/^[1-9]\d*$/.test(raw)) {
    return null;
  }

  const id = Number(raw);

  return Number.isSafeInteger(id)
    ? id
    : null;
}

function quoteFromPath(
  path: string,
): {
  view: QuotationView;
  id: string | null;
} {
  if (
    path === "/quotations" ||
    path === "/quotations/new"
  ) {
    return {
      view: "select-category",
      id: null,
    };
  }

  if (path === "/quotations/automation") {
    return {
      view: "overview",
      id: null,
    };
  }

  if (path === "/quotations/new/automation") {
    return {
      view: "create",
      id: null,
    };
  }

  if (/^\/quotations\/general\/?$/.test(path)) {
    return {
      view: "select-category",
      id: null,
    };
  }

  const match = path.match(
    /^\/quotations\/([^/]+)(\/edit)?$/,
  );

  if (match) {
    return {
      view: match[2] ? "editor" : "detail",
      id: decodeURIComponent(match[1]),
    };
  }

  return {
    view: "select-category",
    id: null,
  };
}

function normalizeColumnName(
  value: string,
): string {
  return value.trim().replace(/\s+/g, " ").toLowerCase();
}

function parseDropdownOptions(
  value: string,
): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function validDropdownOptions(
  options: string[],
): boolean {
  return (
    options.length >= 1 &&
    options.length <= 30 &&
    options.every(
      (option) =>
        option.length > 0 &&
        option.length <= 100,
    ) &&
    new Set(
      options.map((option) =>
        option.toLowerCase(),
      ),
    ).size === options.length
  );
}

function getProjectValue(
  project: Project,
  columnId: string,
): string {
  const value = project.field_values?.[columnId];

  if (typeof value === "string") {
    return value;
  }

  if (columnId === "project_name") {
    return project.name;
  }

  if (columnId === "location") {
    return project.location;
  }

  if (columnId === "status") {
    return (
      STAGE_TO_DEFAULT_STATUS[project.stage] || ""
    );
  }

  return "";
}

function formatProjectCell(
  project: Project,
  column: ProjectColumn,
  users: User[],
  serialNumber: number,
  openProject: () => void,
): ReactNode {
  if (column.type === "serial") {
    return serialNumber;
  }

  const value = getProjectValue(
    project,
    column.id,
  );

  if (column.id === "project_name") {
    return (
      <button
        type="button"
        className="project-name-link"
        onClick={openProject}
      >
        {value || project.name}
      </button>
    );
  }

  if (!value.trim()) {
    return "—";
  }

  if (column.type === "currency") {
    const amount = Number(value);

    return Number.isFinite(amount)
      ? new Intl.NumberFormat("en-IN", {
          style: "currency",
          currency: "INR",
          maximumFractionDigits: 2,
        }).format(amount)
      : value;
  }

  if (column.type === "employee") {
    const employee = users.find(
      (item) => String(item.id) === value,
    );

    return employee?.full_name || `Employee #${value}`;
  }

  if (column.id === "status") {
    return (
      <span className="project-stage">
        {value}
      </span>
    );
  }

  return value;
}

// --------------------------------------------------
// Project quotation management
// --------------------------------------------------

type ProjectQuote = {
  id: string;
  project_id?: number | null;
  status: string;
  customer?: {
    name?: string;
    quotation_number?: string;
  };
};

function ProjectQuotationsPanel({
  projectId,
  projectName,
  onBack,
  onOpen,
}: {
  projectId: number;
  projectName: string;
  onBack: () => void;
  onOpen: (id: string) => void;
}) {
  const { getToken } = useAuth();

  const [linked, setLinked] = useState<ProjectQuote[]>([]);
  const [available, setAvailable] = useState<ProjectQuote[]>([]);
  const [chosen, setChosen] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const api = useCallback(
    async (
      path: string,
      method = "GET",
    ) => {
      const token = await getToken();

      if (!token) {
        throw new Error("Authentication required");
      }

      const response = await fetch(
        `${API_URL}${path}`,
        {
          method,
          headers: {
            Authorization: `Bearer ${token}`,
          },
        },
      );

      if (!response.ok) {
        let detail = `Request failed (${response.status})`;

        try {
          const body: unknown =
            await response.json();

          if (
            body &&
            typeof body === "object" &&
            "detail" in body &&
            typeof body.detail === "string"
          ) {
            detail = body.detail;
          }
        } catch {
          // Keep status message.
        }

        throw new Error(detail);
      }

      return response.status === 204
        ? null
        : response.json();
    },
    [getToken],
  );

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [projectQuotes, allQuotes] =
        await Promise.all([
          api(`/api/projects/${projectId}/quotations`),
          api("/api/inquiries"),
        ]);

      setLinked(projectQuotes as ProjectQuote[]);

      setAvailable(
        (allQuotes as ProjectQuote[]).filter(
          (quote) => quote.project_id == null,
        ),
      );
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Unable to load project quotations",
      );
    } finally {
      setLoading(false);
    }
  }, [api, projectId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const link = async () => {
    if (!chosen || saving) return;

    setSaving(true);
    setError("");
    setNotice("");

    try {
      await api(
        `/api/projects/${projectId}/quotations/${encodeURIComponent(chosen)}`,
        "POST",
      );

      setChosen("");
      await refresh();

      setNotice("Quotation linked to this project.");
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Unable to link quotation",
      );
    } finally {
      setSaving(false);
    }
  };

  const unlink = async (id: string) => {
    if (saving) return;

    setSaving(true);
    setError("");
    setNotice("");

    try {
      await api(
        `/api/projects/${projectId}/quotations/${encodeURIComponent(id)}`,
        "DELETE",
      );

      await refresh();

      setNotice(
        "Quotation unlinked; the quotation was not deleted.",
      );
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Unable to unlink quotation",
      );
    } finally {
      setSaving(false);
    }
  };

  const label = (quote: ProjectQuote) =>
    quote.customer?.quotation_number?.trim() ||
    quote.id.slice(0, 8).toUpperCase();

  const cardStyle = {
    background: "#fff",
    border: "1px solid #e4eaf3",
    borderRadius: 14,
    padding: 22,
  };

  return (
    <div
      className="module-page"
      style={{ display: "grid", gap: 18 }}
    >
      <div
        className="module-overview-heading"
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
        }}
      >
        <div>
          <button
            type="button"
            className="secondary"
            onClick={onBack}
          >
            ← Back to project
          </button>

          <h1 style={{ marginTop: 14 }}>
            Project Quotations
          </h1>

          <p style={{ color: "#64748b", margin: "4px 0 0" }}>
            {projectName}
          </p>
        </div>

        <button
          type="button"
          className="secondary"
          disabled={loading || saving}
          onClick={() => void refresh()}
        >
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && (
        <p className="users-error" role="alert">
          {error}
        </p>
      )}

      {notice && (
        <p className="users-notice" role="status">
          {notice}
        </p>
      )}

      <section className="module-stats">
        <div>
          <span>Linked quotations</span>
          <strong>{loading ? "…" : linked.length}</strong>
        </div>

        <div>
          <span>Completed</span>
          <strong>
            {loading
              ? "…"
              : linked.filter(
                  (quote) => quote.status === "Completed",
                ).length}
          </strong>
        </div>

        <div>
          <span>Pending</span>
          <strong>
            {loading
              ? "…"
              : linked.filter(
                  (quote) => quote.status === "Pending",
                ).length}
          </strong>
        </div>

        <div>
          <span>Draft</span>
          <strong>
            {loading
              ? "…"
              : linked.filter(
                  (quote) => quote.status === "Draft",
                ).length}
          </strong>
        </div>
      </section>

      <section className="panel" style={cardStyle}>
        <div className="panel-title">
          <h2>Link existing quotation</h2>
        </div>

        <div className="users-actions">
          <select
            aria-label="Available unlinked quotations"
            value={chosen}
            disabled={loading || saving}
            onChange={(event) =>
              setChosen(event.target.value)
            }
            style={{
              flex: "1 1 260px",
              padding: 12,
            }}
          >
            <option value="">
              Select an unlinked quotation
            </option>

            {available.map((quote) => (
              <option
                key={quote.id}
                value={quote.id}
              >
                {label(quote)} —{" "}
                {quote.customer?.name || "Unnamed customer"}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={!chosen || saving || loading}
            onClick={() => void link()}
          >
            <Plus size={15} />
            {saving ? "Saving…" : "Link quotation"}
          </button>
        </div>
      </section>

      <section className="panel" style={cardStyle}>
        <div className="panel-title">
          <h2>Linked quotations ({linked.length})</h2>
        </div>

        {loading ? (
          <p className="users-state">
            Loading quotations…
          </p>
        ) : linked.length === 0 ? (
          <p className="users-state">
            No quotations linked to this project.
          </p>
        ) : (
          <div className="user-table-wrap">
            <table className="user-table">
              <thead>
                <tr>
                  <th>Quotation no.</th>
                  <th>Customer</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {linked.map((quote) => (
                  <tr key={quote.id}>
                    <td>{label(quote)}</td>
                    <td>
                      {quote.customer?.name || "—"}
                    </td>
                    <td>{quote.status}</td>
                    <td>
                      <div className="project-row-actions">
                        <button
                          type="button"
                          className="secondary"
                          onClick={() => onOpen(quote.id)}
                        >
                          Open
                        </button>
                        <button
                          type="button"
                          className="secondary"
                          disabled={saving}
                          onClick={() => void unlink(quote.id)}
                        >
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
      </section>
    </div>
  );
}

// --------------------------------------------------
// Dashboard
// --------------------------------------------------

export default function Dashboard({
  user,
}: {
  user: User;
}) {
  const moduleBackHandlerRef = useRef<(() => void) | null>(null);
  const { getToken } = useAuth();
  const { user: clerkUser } = useUser();

  const clerkEmail =
    clerkUser?.primaryEmailAddress?.emailAddress?.trim();

  const storedEmail = user.email?.trim() || "";

  const profileEmail =
    clerkEmail ||
    (storedEmail.toUpperCase() !== "YOUR_LOGIN_EMAIL"
      ? storedEmail
      : "");

  const [flagClock, setFlagClock] = useState(
    () => Date.now(),
  );

  useEffect(() => {
    const timer = window.setInterval(
      () => setFlagClock(Date.now()),
      60_000,
    );

    return () => window.clearInterval(timer);
  }, []);

  const [route, setRoute] = useState(() =>
    routeFromPath(window.location.pathname),
  );

  const [quotationCreateProjectId, setQuotationCreateProjectId] =
    useState<number | null>(() =>
      projectIdFromCreateUrl(window.location.href),
    );

  const page = route.page;

  const [selectedProjectId, setSelectedProjectId] =
    useState<number | null>(route.projectId);

  const [menuOpen, setMenuOpen] = useState(false);

  const [projectsExpanded, setProjectsExpanded] =
    useState(() =>
      window.location.pathname.startsWith("/projects"),
    );

  const [quotationsExpanded, setQuotationsExpanded] =
    useState(() =>
      window.location.pathname.startsWith("/quotations"),
    );

  const [quotationItems, setQuotationItems] =
    useState<QuotationNavItem[]>([]);

  const [quotationView, setQuotationView] =
    useState<QuotationView>(() =>
      quoteFromPath(window.location.pathname).view,
    );

  const [quotationId, setQuotationId] =
    useState<string | null>(() =>
      quoteFromPath(window.location.pathname).id,
    );

  function navigate(path: string) {
    const url = new URL(
      path,
      window.location.origin,
    );

    if (
      window.location.pathname +
        window.location.search !==
      url.pathname + url.search
    ) {
      window.history.pushState(
        null,
        "",
        url.pathname + url.search,
      );
    }

    const next = routeFromPath(url.pathname);

    setQuotationCreateProjectId(
      projectIdFromCreateUrl(url.href),
    );

    if (next.page === "Quotations") {
      const quotationRoute = quoteFromPath(
        url.pathname,
      );

      setQuotationView(quotationRoute.view);
      setQuotationId(quotationRoute.id);
      setQuotationsExpanded(true);
      setProjectsExpanded(false);
    } else if (path.startsWith("/projects/")) {
      setProjectsExpanded(true);
      setQuotationsExpanded(false);
    }

    setRoute(next);
    setSelectedProjectId(next.projectId);
    setMenuOpen(false);

    window.scrollTo(0, 0);
  }

  useEffect(() => {
    function onBackForward() {
      const next = routeFromPath(
        window.location.pathname,
      );

      setQuotationCreateProjectId(
        projectIdFromCreateUrl(window.location.href),
      );

      const quotationRoute = quoteFromPath(
        window.location.pathname,
      );

      setQuotationView(quotationRoute.view);
      setQuotationId(quotationRoute.id);
      setRoute(next);
      setSelectedProjectId(next.projectId);

      if (next.page === "Quotations") {
        setQuotationsExpanded(true);
        setProjectsExpanded(false);
      } else if (
        next.page === "Projects" ||
        next.page === "Project Details" ||
        next.page === "Project Tasks" ||
        next.page === "Project Quotations"
      ) {
        setProjectsExpanded(true);
        setQuotationsExpanded(false);
      } else {
        setProjectsExpanded(false);
        setQuotationsExpanded(false);
      }
    }

    window.addEventListener(
      "popstate",
      onBackForward,
    );

    return () =>
      window.removeEventListener(
        "popstate",
        onBackForward,
      );
  }, []);

  const handleQuotationView = useCallback(
    (
      next: QuotationView,
      id?: string | null,
    ) => {
      const target =
        next === "select-category"
          ? "/quotations"
          : next === "overview"
            ? "/quotations/automation"
            : next === "create"
              ? "/quotations/new/automation"
              : id
                ? `/quotations/${encodeURIComponent(id)}${
                    next === "editor" ? "/edit" : ""
                  }`
                : "/quotations/automation";

      if (window.location.pathname !== target) {
        window.history.pushState(null, "", target);
      }

      setRoute({
        page: "Quotations",
        projectId: null,
      });

      setSelectedProjectId(null);
      setQuotationView(next);
      setQuotationCreateProjectId(null);

      setQuotationId(
        next === "create" ||
          next === "overview" ||
          next === "select-category"
          ? null
          : (id ?? null),
      );

      setQuotationsExpanded(true);
      setProjectsExpanded(false);
      setMenuOpen(false);

      window.scrollTo(0, 0);
    },
    [],
  );

  const handleGlobalBack = useCallback(() => {
    const action = resolveGlobalBackAction(
      window.location.pathname,
    );

    if (action.type === "return-to-b2b") {
      if (document.referrer) {
        window.parent.postMessage(
          { type: "B2B_QUOTATIONS_BACK" },
          new URL(document.referrer).origin,
        );
      }
      return;
    }

    if (action.type === "automation") {
      handleQuotationView(action.view);
      return;
    }

    if (action.type === "module") {
      const back = moduleBackHandlerRef.current;
      if (back) {
        back();
      } else {
        navigate(action.fallback);
      }
      return;
    }

    navigate(action.path);
  }, [handleQuotationView, navigate]);

  const setModuleBackHandler = useCallback(
    (handler: (() => void) | null) => {
      moduleBackHandlerRef.current = handler;
    },
    [],
  );

  const handleQuotationList = useCallback(
    (items: QuotationNavItem[]) => {
      setQuotationItems(items);
    },
    [],
  );

  // --------------------------------------------------
  // Quotation statistics
  // --------------------------------------------------

  type QuotationSummary = {
    id: string;
    status: string;
    completed_at?: string | null;
    customer?: {
      quotation_number?: string;
      name?: string;
      project?: string;
    };
  };

  const [quotationSummaries, setQuotationSummaries] =
    useState<QuotationSummary[]>([]);

  const [quotationLoading, setQuotationLoading] =
    useState(true);

  const [quotationError, setQuotationError] =
    useState("");

  const loadQuotationSummaries = useCallback(
    async () => {
      setQuotationLoading(true);

      try {
        const token = await getToken();

        if (!token) {
          throw new Error(
            "Sign in to load quotation statistics.",
          );
        }

        const response = await fetch(
          `${API_URL}/api/inquiries`,
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          },
        );

        if (!response.ok) {
          throw new Error(
            `Quotation API returned ${response.status}`,
          );
        }

        const records: QuotationSummary[] =
          await response.json();

        setQuotationSummaries(records);
        setQuotationError("");
      } catch (error) {
        setQuotationError(
          error instanceof Error
            ? error.message
            : "Unable to load quotations",
        );
      } finally {
        setQuotationLoading(false);
      }
    },
    [getToken],
  );

  useEffect(() => {
    if (
      page === "Dashboard" ||
      page === "Quotations" ||
      page === "Reports"
    ) {
      void loadQuotationSummaries();
    }
  }, [
    page,
    quotationView,
    loadQuotationSummaries,
  ]);

  // --------------------------------------------------
  // Employee management
  // --------------------------------------------------

  const [users, setUsers] = useState<User[]>([]);
  const [usersLoading, setUsersLoading] =
    useState(false);
  const [usersError, setUsersError] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);

  const [updatingUserId, setUpdatingUserId] =
    useState<number | null>(null);

  const [notice, setNotice] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [role, setRole] =
    useState<Role>("employee");

  const loadUsers = useCallback(
    async (signal?: AbortSignal) => {
      setUsersLoading(true);
      setUsersError("");

      try {
        const token = await getToken();

        if (!token) {
          throw new Error(
            "Clerk session is unavailable. Please sign in again.",
          );
        }

        const response = await fetch(
          `${API_URL}/api/users`,
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
            signal,
          },
        );

        if (!response.ok) {
          if (response.status === 401) {
            throw new Error(
              "Session rejected by backend. Sign in again.",
            );
          }

          if (response.status === 403) {
            throw new Error(
              "Administrator access required.",
            );
          }

          throw new Error(
            `Could not load users (${response.status}).`,
          );
        }

        const data: UsersResponse =
          await response.json();

        if (!signal?.aborted) {
          setUsers(data.users);
        }
      } catch (error) {
        if (!signal?.aborted) {
          setUsersError(
            error instanceof Error
              ? error.message
              : "Unable to load users.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setUsersLoading(false);
        }
      }
    },
    [getToken],
  );

  useEffect(() => {
    if (
      page !== "Employees" &&
      page !== "Dashboard" &&
      page !== "Reports" &&
      page !== "Projects" &&
      page !== "Project Details"
    ) {
      return;
    }

    const controller = new AbortController();

    void loadUsers(controller.signal);

    return () => controller.abort();
  }, [page, loadUsers]);

  // --------------------------------------------------
  // Projects and shared columns
  // --------------------------------------------------

  const [projects, setProjects] =
    useState<Project[]>([]);

  const [projectsLoading, setProjectsLoading] =
    useState(false);

  const [projectsError, setProjectsError] =
    useState("");

  const [projectNotice, setProjectNotice] =
    useState("");

  const [projectSaving, setProjectSaving] =
    useState(false);

  const [projectFormOpen, setProjectFormOpen] =
    useState(false);

  const [editingProjectId, setEditingProjectId] =
    useState<number | null>(null);

  const [projectValues, setProjectValues] =
    useState<Record<string, string>>({});

  const [memberIds, setMemberIds] =
    useState<number[]>([]);

  const [columns, setColumns] =
    useState<ProjectColumn[]>(
      cloneColumns(DEFAULT_COLUMNS),
    );

  const [columnsOpen, setColumnsOpen] =
    useState(false);

  const [columnDraft, setColumnDraft] =
    useState<ProjectColumn[]>(
      cloneColumns(DEFAULT_COLUMNS),
    );

  const [columnSaving, setColumnSaving] =
    useState(false);

  const [columnError, setColumnError] =
    useState("");

  const [columnNotice, setColumnNotice] =
    useState("");

  const [newColumnLabel, setNewColumnLabel] =
    useState("");

  const [newColumnType, setNewColumnType] =
    useState<ProjectColumnType>("text");

  const [newColumnOptions, setNewColumnOptions] =
    useState("");

  const [newColumnRequired, setNewColumnRequired] =
    useState(false);

  const [newColumnVisible, setNewColumnVisible] =
    useState(true);

  const activeColumns = columns.filter(
    (column) => column.active,
  );

  const visibleColumns = columns.filter(
    (column) =>
      column.active && column.visible,
  );

  const activeEmployees = users.filter(
    (person) =>
      person.is_active &&
      person.role === "employee",
  );

  const projectRequest = useCallback(
    async (
      path: string,
      options: RequestInit = {},
    ) => {
      const token = await getToken();

      if (!token) {
        throw new Error(
          "Clerk session unavailable. Sign in again.",
        );
      }

      const response = await fetch(
        `${API_URL}${path}`,
        {
          ...options,
          headers: {
            Authorization: `Bearer ${token}`,
            ...(options.body
              ? { "Content-Type": "application/json" }
              : {}),
            ...options.headers,
          },
        },
      );

      if (!response.ok) {
        let message = `Project request failed (${response.status}).`;

        try {
          const body: {
            detail?: unknown;
          } = await response.json();

          if (typeof body.detail === "string") {
            message = body.detail;
          } else if (
            Array.isArray(body.detail) &&
            body.detail.length
          ) {
            const first = body.detail[0] as {
              msg?: string;
            };

            message =
              first?.msg ||
              "Please check the project fields.";
          }
        } catch {
          // Keep HTTP message.
        }

        throw new Error(message);
      }

      return response.json();
    },
    [getToken],
  );

  const loadProjects = useCallback(
    async (signal?: AbortSignal) => {
      setProjectsLoading(true);
      setProjectsError("");

      try {
        const data: ProjectsResponse =
          await projectRequest(
            "/api/projects",
            { signal },
          );

        if (!signal?.aborted) {
          setProjects(data.projects);
          if (Array.isArray(data.columns)) {
            setColumns(cloneColumns(data.columns));
          }
        }
      } catch (error) {
        if (!signal?.aborted) {
          setProjectsError(
            error instanceof Error
              ? error.message
              : "Unable to load projects.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setProjectsLoading(false);
        }
      }
    },
    [projectRequest],
  );

  useEffect(() => {
    if (
      ![
        "Dashboard",
        "Projects",
        "Project Details",
        "Project Tasks",
        "Project Quotations",
      ].includes(page)
    ) {
      setProjectsLoading(false);
      setProjectsError("");
      return;
    }

    const controller = new AbortController();

    void loadProjects(controller.signal);

    return () => controller.abort();
  }, [page, loadProjects]);

  function resetProjectForm() {
    setProjectFormOpen(false);
    setEditingProjectId(null);
    setProjectValues({});
    setMemberIds([]);
    setProjectsError("");
  }

  function openNewProjectForm() {
    resetProjectForm();

    setProjectValues({
      project_name: "",
      status: "Quotation Preparation",
    });

    setProjectFormOpen(true);
    setProjectNotice("");
  }

  function startEditingProject(
    project: Project,
  ) {
    navigate("/projects");

    const values: Record<string, string> = {};

    for (const column of columns) {
      if (column.type === "serial") continue;

      values[column.id] =
        getProjectValue(project, column.id);
    }

    setEditingProjectId(project.id);
    setProjectValues(values);

    setMemberIds(
      project.members
        .filter(
          (member) =>
            member.id !== project.project_manager_id,
        )
        .map((member) => member.id),
    );

    setProjectFormOpen(true);
    setProjectsError("");
    setProjectNotice("");
  }

  function updateProjectValue(
    columnId: string,
    value: string,
  ) {
    setProjectValues((current) => ({
      ...current,
      [columnId]: value,
    }));
  }

  function toggleProjectMember(id: number) {
    setMemberIds((current) =>
      current.includes(id)
        ? current.filter((value) => value !== id)
        : [...current, id],
    );
  }

  function getSelectedEmployeeIds(): number[] {
    return activeColumns
      .filter(
        (column) => column.type === "employee",
      )
      .map((column) =>
        Number(projectValues[column.id] || 0),
      )
      .filter(
        (id) =>
          Number.isInteger(id) && id > 0,
      );
  }

  async function saveProject(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    setProjectsError("");
    setProjectNotice("");

    const projectName =
      (projectValues.project_name || "").trim();

    if (projectName.length < 2) {
      setProjectsError(
        "Project Name must contain at least two characters.",
      );
      return;
    }

    const fieldValues: Record<string, string> = {};

    for (const column of activeColumns) {
      if (column.type === "serial") continue;

      const value =
        (projectValues[column.id] || "").trim();

      if (column.required && !value) {
        setProjectsError(
          `${column.label} is required.`,
        );
        return;
      }

      fieldValues[column.id] = value;
    }

    const selectedEmployees =
      getSelectedEmployeeIds();

    const finalMemberIds = [
      ...new Set([
        ...memberIds,
        ...selectedEmployees,
      ]),
    ];

    setProjectSaving(true);

    try {
      if (editingProjectId !== null) {
        await projectRequest(
          `/api/projects/${editingProjectId}`,
          {
            method: "PATCH",
            body: JSON.stringify({
              field_values: fieldValues,
            }),
          },
        );

        try {
          await projectRequest(
            `/api/projects/${editingProjectId}/members`,
            {
              method: "PUT",
              body: JSON.stringify({
                member_ids: finalMemberIds,
              }),
            },
          );
        } catch (error) {
          await loadProjects();

          throw new Error(
            "Project values saved, but team update failed: " +
              (error instanceof Error
                ? error.message
                : "Unknown error"),
          );
        }

        setProjectNotice(
          "Project updated successfully.",
        );

        setSelectedProjectId(editingProjectId);
      } else {
        const result: {
          project: Project;
        } = await projectRequest(
          "/api/projects",
          {
            method: "POST",
            body: JSON.stringify({
              field_values: fieldValues,
              member_ids: finalMemberIds,
            }),
          },
        );

        setSelectedProjectId(
          result.project.id,
        );

        setProjectNotice(
          "Project created successfully.",
        );
      }

      resetProjectForm();
      await loadProjects();
    } catch (error) {
      setProjectsError(
        error instanceof Error
          ? error.message
          : "Unable to save project.",
      );
    } finally {
      setProjectSaving(false);
    }
  }

  // --------------------------------------------------
  // Column customization
  // --------------------------------------------------

  function openColumnEditor() {
    setColumnDraft(cloneColumns(columns));
    setColumnsOpen(true);
    setColumnError("");
    setColumnNotice("");
  }

  function closeColumnEditor() {
    setColumnsOpen(false);
    setColumnError("");
  }

  function updateColumn(
    id: string,
    patch: Partial<ProjectColumn>,
  ) {
    setColumnDraft((current) =>
      current.map((column) =>
        column.id === id
          ? { ...column, ...patch }
          : column,
      ),
    );

    setColumnError("");
  }

  function moveColumn(
    index: number,
    direction: -1 | 1,
  ) {
    const target = index + direction;

    if (
      target < 0 ||
      target >= columnDraft.length
    ) {
      return;
    }

    setColumnDraft((current) => {
      const next = [...current];

      [next[index], next[target]] = [
        next[target],
        next[index],
      ];

      return next;
    });
  }

  function editDropdownChoices(
    column: ProjectColumn,
  ) {
    const raw = window.prompt(
      `Dropdown options for ${column.label} (comma-separated)`,
      column.options.join(", "),
    );

    if (raw === null) return;

    const options =
      parseDropdownOptions(raw);

    if (!validDropdownOptions(options)) {
      setColumnError(
        "Provide 1–30 unique dropdown options, " +
          "each up to 100 characters.",
      );
      return;
    }

    updateColumn(column.id, {
      options,
    });
  }

  function archiveColumn(
    column: ProjectColumn,
  ) {
    if (column.id === "project_name") {
      setColumnError(
        "Project Name cannot be archived because project links depend on it. You can rename or hide the heading.",
      );
      return;
    }

    if (
      !window.confirm(
        `Archive "${column.label}"? The column will disappear from the form and table, but saved values will be retained.`,
      )
    ) {
      return;
    }

    updateColumn(column.id, {
      active: false,
      visible: false,
    });
  }

  function addColumn() {
    const label =
      newColumnLabel.trim().replace(/\s+/g, " ");

    if (!label || label.length > 100) {
      setColumnError(
        "Enter a column name up to 100 characters.",
      );
      return;
    }

    if (columnDraft.length >= 50) {
      setColumnError(
        "The Projects table supports at most 50 column definitions.",
      );
      return;
    }

    const alreadyExists = columnDraft.some(
      (column) =>
        column.active &&
        normalizeColumnName(column.label) ===
          normalizeColumnName(label),
    );

    if (alreadyExists) {
      setColumnError(
        "A column with that name already exists.",
      );
      return;
    }

    const options =
      newColumnType === "select"
        ? parseDropdownOptions(newColumnOptions)
        : [];

    if (
      newColumnType === "select" &&
      !validDropdownOptions(options)
    ) {
      setColumnError(
        "Dropdown columns require 1–30 unique choices.",
      );
      return;
    }

    const id =
      "custom_" +
      crypto.randomUUID().replaceAll("-", "");

    setColumnDraft((current) => [
      ...current,
      {
        id,
        label,
        type: newColumnType,
        options,
        visible: newColumnVisible,
        active: true,
        required: newColumnRequired,
      },
    ]);

    setNewColumnLabel("");
    setNewColumnType("text");
    setNewColumnOptions("");
    setNewColumnRequired(false);
    setNewColumnVisible(true);
    setColumnError("");
  }

  async function saveColumns() {
    setColumnError("");
    setColumnNotice("");

    const active = columnDraft.filter(
      (column) => column.active,
    );

    const names = active.map(
      (column) =>
        normalizeColumnName(column.label),
    );

    if (new Set(names).size !== names.length) {
      setColumnError(
        "Active column names must be unique.",
      );
      return;
    }

    if (
      !active.some(
        (column) =>
          column.id === "project_name",
      )
    ) {
      setColumnError(
        "Project Name cannot be archived.",
      );
      return;
    }

    setColumnSaving(true);

    try {
      const result: {
        columns: ProjectColumn[];
      } = await projectRequest(
        "/api/projects/columns",
        {
          method: "PUT",
          body: JSON.stringify({
            columns: columnDraft,
          }),
        },
      );

      setColumns(cloneColumns(result.columns));
      setColumnDraft(cloneColumns(result.columns));
      setColumnsOpen(false);

      setColumnNotice(
        "Project columns updated successfully.",
      );

      await loadProjects();
    } catch (error) {
      setColumnError(
        error instanceof Error
          ? error.message
          : "Unable to save column settings.",
      );
    } finally {
      setColumnSaving(false);
    }
  }

  // --------------------------------------------------
  // Tasks: preserve existing behavior
  // --------------------------------------------------

  const [tasks, setTasks] =
    useState<Task[]>([]);

  const [tasksLoading, setTasksLoading] =
    useState(false);

  const [tasksError, setTasksError] =
    useState("");

  const [taskNotice, setTaskNotice] =
    useState("");

  const [taskSaving, setTaskSaving] =
    useState(false);

  const [taskFormOpen, setTaskFormOpen] =
    useState(false);

  const [editingTaskId, setEditingTaskId] =
    useState<number | null>(null);

  const [taskTitle, setTaskTitle] =
    useState("");

  const [taskDescription, setTaskDescription] =
    useState("");

  const [taskAssignee, setTaskAssignee] =
    useState<number | null>(null);

  const [taskPriority, setTaskPriority] =
    useState<TaskPriority>("medium");

  const [taskStatus, setTaskStatus] =
    useState<TaskStatus>("pending");

  const [taskDueDate, setTaskDueDate] =
    useState("");

  const [selectedTaskId, setSelectedTaskId] =
    useState<number | null>(null);

  const [taskUpdates, setTaskUpdates] =
    useState<TaskUpdate[]>([]);

  const [updatesLoading, setUpdatesLoading] =
    useState(false);

  const [updatePercent, setUpdatePercent] =
    useState(0);

  const [updateNote, setUpdateNote] =
    useState("");

  const taskRequest = useCallback(
    async (
      path: string,
      init?: RequestInit,
    ) => {
      const token = await getToken();

      if (!token) {
        throw new Error(
          "Clerk session unavailable. Sign in again.",
        );
      }

      const response = await fetch(
        `${API_URL}${path}`,
        {
          ...init,
          headers: {
            Authorization: `Bearer ${token}`,
            ...(init?.body
              ? { "Content-Type": "application/json" }
              : {}),
            ...init?.headers,
          },
        },
      );

      if (!response.ok) {
        let message =
          `Task request failed (${response.status}).`;

        try {
          const body: {
            detail?: unknown;
          } = await response.json();

          if (
            typeof body.detail === "string"
          ) {
            message = body.detail;
          }
        } catch {
          // Preserve HTTP status.
        }

        throw new Error(message);
      }

      return response.json();
    },
    [getToken],
  );

  const [overviewTasks, setOverviewTasks] =
    useState<Task[]>([]);

  const [
    overviewTasksLoading,
    setOverviewTasksLoading,
  ] = useState(false);

  const [
    overviewTasksError,
    setOverviewTasksError,
  ] = useState("");

  useEffect(() => {
    if (
      (page !== "Dashboard" &&
        page !== "Reports") ||
      projectsLoading ||
      projectsError
    ) {
      return;
    }

    const controller = new AbortController();

    async function loadOverviewTasks() {
      setOverviewTasksLoading(true);
      setOverviewTasksError("");

      try {
        const collected: Task[] = [];

        for (
          let i = 0;
          i < projects.length;
          i += 5
        ) {
          const batch = projects.slice(
            i,
            i + 5,
          );

          const results = await Promise.all(
            batch.map(async (project) => {
              const result: {
                tasks: Task[];
              } = await taskRequest(
                `/api/projects/${project.id}/tasks`,
                {
                  signal: controller.signal,
                },
              );

              return result.tasks;
            }),
          );

          if (controller.signal.aborted) {
            return;
          }

          results.forEach((rows) =>
            collected.push(...rows),
          );
        }

        if (!controller.signal.aborted) {
          setOverviewTasks(collected);
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setOverviewTasks([]);
          setOverviewTasksError(
            error instanceof Error
              ? error.message
              : "Task analytics unavailable.",
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setOverviewTasksLoading(false);
        }
      }
    }

    void loadOverviewTasks();

    return () => controller.abort();
  }, [
    page,
    projects,
    projectsLoading,
    projectsError,
    taskRequest,
  ]);

  const loadTasks = useCallback(
    async (
      projectId: number,
      signal?: AbortSignal,
    ) => {
      setTasksLoading(true);
      setTasksError("");

      try {
        const data: {
          tasks: Task[];
        } = await taskRequest(
          `/api/projects/${projectId}/tasks`,
          { signal },
        );

        if (!signal?.aborted) {
          setTasks(data.tasks);
        }
      } catch (error) {
        if (!signal?.aborted) {
          setTasksError(
            error instanceof Error
              ? error.message
              : "Unable to load tasks.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setTasksLoading(false);
        }
      }
    },
    [taskRequest],
  );

  const loadTaskUpdates = useCallback(
    async (
      projectId: number,
      taskId: number,
      signal?: AbortSignal,
    ) => {
      setUpdatesLoading(true);

      try {
        const data: {
          updates: TaskUpdate[];
        } = await taskRequest(
          `/api/projects/${projectId}/tasks/${taskId}/updates`,
          { signal },
        );

        if (!signal?.aborted) {
          setTaskUpdates(data.updates);
        }
      } catch (error) {
        if (!signal?.aborted) {
          setTasksError(
            error instanceof Error
              ? error.message
              : "Unable to load progress history.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setUpdatesLoading(false);
        }
      }
    },
    [taskRequest],
  );

  useEffect(() => {
    setTasks([]);
    setSelectedTaskId(null);
    setTaskUpdates([]);
    setTaskFormOpen(false);
    setEditingTaskId(null);
    setTaskNotice("");
    setTasksError("");

    if (
      page !== "Project Tasks" ||
      selectedProjectId === null
    ) {
      return;
    }

    const controller = new AbortController();

    void loadTasks(
      selectedProjectId,
      controller.signal,
    );

    return () => controller.abort();
  }, [
    page,
    selectedProjectId,
    loadTasks,
  ]);

  useEffect(() => {
    setTaskUpdates([]);

    if (
      page !== "Project Tasks" ||
      selectedProjectId === null ||
      selectedTaskId === null
    ) {
      return;
    }

    const controller = new AbortController();

    void loadTaskUpdates(
      selectedProjectId,
      selectedTaskId,
      controller.signal,
    );

    return () => controller.abort();
  }, [
    page,
    selectedProjectId,
    selectedTaskId,
    loadTaskUpdates,
  ]);

  function resetTaskForm() {
    setTaskFormOpen(false);
    setEditingTaskId(null);
    setTaskTitle("");
    setTaskDescription("");
    setTaskAssignee(null);
    setTaskPriority("medium");
    setTaskStatus("pending");
    setTaskDueDate("");
  }

  function editTask(task: Task) {
    setEditingTaskId(task.id);
    setTaskFormOpen(true);
    setTaskTitle(task.title);
    setTaskDescription(task.description);
    setTaskAssignee(task.assigned_to);
    setTaskPriority(task.priority);
    setTaskStatus(task.status);
    setTaskDueDate(
      dateToLocalInput(task.due_date),
    );
    setTasksError("");
  }

  const selectedProject =
    projects.find(
      (project) =>
        project.id === selectedProjectId,
    ) ?? null;

  const selectedTask =
    tasks.find(
      (task) =>
        task.id === selectedTaskId,
    ) ?? null;

  const currentProjectMembers =
    selectedProject?.members.filter(
      (member) => member.is_active,
    ) ?? [];

  async function saveTask(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (selectedProjectId === null) {
      return;
    }

    const assignee =
      currentProjectMembers.find(
        (member) =>
          member.id === taskAssignee &&
          member.is_active,
      );

    if (!assignee) {
      setTasksError(
        "Select an active employee assigned to this project.",
      );
      return;
    }

    if (taskTitle.trim().length < 2) {
      setTasksError(
        "Task title must contain at least two characters.",
      );
      return;
    }

    setTaskSaving(true);
    setTasksError("");
    setTaskNotice("");

    try {
      const payload = {
        title: taskTitle.trim(),
        description: taskDescription.trim(),
        assigned_to: assignee.id,
        priority: taskPriority,
        due_date: taskDueDate
          ? new Date(
              taskDueDate,
            ).toISOString()
          : null,
      };

      if (editingTaskId === null) {
        await taskRequest(
          `/api/projects/${selectedProjectId}/tasks`,
          {
            method: "POST",
            body: JSON.stringify(payload),
          },
        );

        setTaskNotice(
          "Task created successfully.",
        );
      } else {
        await taskRequest(
          `/api/projects/${selectedProjectId}/tasks/${editingTaskId}`,
          {
            method: "PATCH",
            body: JSON.stringify({
              ...payload,
              status: taskStatus,
            }),
          },
        );

        setTaskNotice(
          "Task updated successfully.",
        );
      }

      resetTaskForm();
      await loadTasks(selectedProjectId);
    } catch (error) {
      setTasksError(
        error instanceof Error
          ? error.message
          : "Could not save task.",
      );
    } finally {
      setTaskSaving(false);
    }
  }

  async function submitTaskProgress(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (
      selectedProjectId === null ||
      selectedTaskId === null
    ) {
      return;
    }

    if (!updateNote.trim()) {
      setTasksError(
        "Write a progress update note.",
      );
      return;
    }

    const task = tasks.find(
      (item) =>
        item.id === selectedTaskId,
    );

    if (
      !task ||
      !Number.isInteger(updatePercent) ||
      updatePercent < task.progress_percentage ||
      updatePercent > 100
    ) {
      setTasksError(
        "Progress must be between the current percentage and 100.",
      );
      return;
    }

    setTaskSaving(true);
    setTasksError("");
    setTaskNotice("");

    try {
      await taskRequest(
        `/api/projects/${selectedProjectId}/tasks/${selectedTaskId}/updates`,
        {
          method: "POST",
          body: JSON.stringify({
            progress_percentage: updatePercent,
            note: updateNote.trim(),
          }),
        },
      );

      setUpdateNote("");

      setTaskNotice(
        "Progress saved to audit history.",
      );

      await Promise.all([
        loadTasks(selectedProjectId),
        loadTaskUpdates(
          selectedProjectId,
          selectedTaskId,
        ),
      ]);
    } catch (error) {
      setTasksError(
        error instanceof Error
          ? error.message
          : "Could not save progress.",
      );
    } finally {
      setTaskSaving(false);
    }
  }

  // --------------------------------------------------
  // User create / update
  // --------------------------------------------------

  async function createUser(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    setNotice("");
    setUsersError("");

    if (password.length < 12) {
      setUsersError(
        "Initial password must contain at least 12 characters.",
      );
      return;
    }

    setSaving(true);

    try {
      const token = await getToken();

      if (!token) {
        throw new Error(
          "Clerk session is unavailable. Please sign in again.",
        );
      }

      const response = await fetch(
        `${API_URL}/api/users`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            full_name: fullName.trim(),
            email: email.trim().toLowerCase(),
            password,
            role,
          }),
        },
      );

      if (!response.ok) {
        let detail =
          `User creation failed (${response.status}).`;

        try {
          const errorBody: {
            detail?: unknown;
          } = await response.json();

          if (
            typeof errorBody.detail === "string"
          ) {
            detail = errorBody.detail;
          }
        } catch {
          // Preserve HTTP status.
        }

        throw new Error(detail);
      }

      setShowForm(false);
      setFullName("");
      setEmail("");
      setPassword("");
      setRole("employee");

      setNotice(
        "User created in Clerk and PostgreSQL.",
      );

      await loadUsers();
    } catch (error) {
      setUsersError(
        error instanceof Error
          ? error.message
          : "Unable to create user.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function updateUser(
    target: User,
    change: "role" | "status",
    value: Role | boolean,
  ) {
    if (
      target.id === user.id ||
      target.role === "super_admin"
    ) {
      return;
    }

    const description =
      change === "role"
        ? `Change ${target.full_name}'s role to ${String(value)}?`
        : `${value ? "Activate" : "Deactivate"} ${target.full_name}'s access?`;

    if (!window.confirm(description)) {
      return;
    }

    setUpdatingUserId(target.id);
    setUsersError("");
    setNotice("");

    try {
      const token = await getToken();

      if (!token) {
        throw new Error(
          "Clerk session is unavailable. Please sign in again.",
        );
      }

      const response = await fetch(
        `${API_URL}/api/users/${target.id}/${change}`,
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify(
            change === "role"
              ? { role: value }
              : { is_active: value },
          ),
        },
      );

      if (!response.ok) {
        let detail =
          `Update failed (${response.status}).`;

        try {
          const body: {
            detail?: unknown;
          } = await response.json();

          if (
            typeof body.detail === "string"
          ) {
            detail = body.detail;
          }
        } catch {
          // Preserve status.
        }

        throw new Error(detail);
      }

      const data: {
        user: User;
        message?: string;
      } = await response.json();

      setUsers((current) =>
        current.map((item) =>
          item.id === target.id
            ? data.user
            : item,
        ),
      );

      setNotice(
        data.message ||
          "User updated successfully.",
      );
    } catch (error) {
      setUsersError(
        error instanceof Error
          ? error.message
          : "Unable to update user.",
      );
    } finally {
      setUpdatingUserId(null);
    }
  }

  // --------------------------------------------------
  // Dashboard statistics
  // --------------------------------------------------

  const projectCounts = {
    total: projects.length,
    inProgress: projects.filter(
      (project) =>
        project.stage === "in_progress",
    ).length,
    pending: projects.filter(
      (project) =>
        project.stage === "pending",
    ).length,
    completed: projects.filter(
      (project) =>
        project.stage === "completed",
    ).length,
  };

  const taskCounts = {
    total: overviewTasks.length,
    pending: overviewTasks.filter(
      (task) => task.status === "pending",
    ).length,
    inProgress: overviewTasks.filter(
      (task) => task.status === "in_progress",
    ).length,
    completed: overviewTasks.filter(
      (task) => task.status === "completed",
    ).length,
    overdue: overviewTasks.filter(
      (task) =>
        isTaskOverdue(task, flagClock),
    ).length,
  };

  const tasksRemaining =
    taskCounts.total - taskCounts.completed;

  const taskSlices = [
    {
      label: "Completed",
      count: taskCounts.completed,
      color: "#168c78",
    },
    {
      label: "In progress",
      count: overviewTasks.filter(
        (task) =>
          task.status === "in_progress" &&
          !isTaskOverdue(task, flagClock),
      ).length,
      color: "#4169db",
    },
    {
      label: "Pending",
      count: overviewTasks.filter(
        (task) =>
          task.status === "pending" &&
          !isTaskOverdue(task, flagClock),
      ).length,
      color: "#e6ac52",
    },
    {
      label: "Red flags",
      count: taskCounts.overdue,
      color: "#e35b66",
    },
  ];

  let cursor = 0;

  const donutStops = taskSlices.map(
    (slice) => {
      const from = cursor;

      cursor += taskCounts.total
        ? (slice.count / taskCounts.total) * 100
        : 0;

      return (
        `${slice.color} ${from}% ${cursor}%`
      );
    },
  );

  const donutBackground =
    taskCounts.total
      ? `conic-gradient(${donutStops.join(", ")})`
      : "conic-gradient(#e8edf5 0% 100%)";

  const hasCompletionDates = projects.every(
    (project) =>
      Object.prototype.hasOwnProperty.call(
        project,
        "completed_at",
      ),
  );

  const monthlyProjectCompletions =
    Array.from(
      { length: 6 },
      (_, index) => {
        const now = new Date(flagClock);

        const start = new Date(
          now.getFullYear(),
          now.getMonth() - (5 - index),
          1,
        );

        const year = start.getFullYear();
        const month = start.getMonth();

        return {
          key: `${year}-${month}`,
          label: start.toLocaleDateString(
            undefined,
            {
              month: "short",
              year: "2-digit",
            },
          ),
          count: projects.filter(
            (project) => {
              if (
                project.stage !== "completed" ||
                !project.completed_at
              ) {
                return false;
              }

              const completed = new Date(
                project.completed_at,
              );

              return (
                !Number.isNaN(completed.getTime()) &&
                completed.getFullYear() === year &&
                completed.getMonth() === month
              );
            },
          ).length,
        };
      },
    );

  const quotationTotals = {
    total: quotationSummaries.length,
    completed: quotationSummaries.filter(
      (item) =>
        item.status === "Completed",
    ).length,
    pending: quotationSummaries.filter(
      (item) =>
        item.status === "Pending",
    ).length,
    draft: quotationSummaries.filter(
      (item) =>
        item.status === "Draft",
    ).length,
  };

  const quotationCompletionTracking =
    quotationSummaries.length === 0 ||
    quotationSummaries.every(
      (item) =>
        "completed_at" in item,
    );

  const monthlyQuotationCompletions =
    monthlyProjectCompletions.map(
      (month, index) => {
        const now = new Date(flagClock);

        const target = new Date(
          now.getFullYear(),
          now.getMonth() - (5 - index),
          1,
        );

        return {
          ...month,
          count: quotationSummaries.filter(
            (item) => {
              if (
                item.status !== "Completed" ||
                !item.completed_at
              ) {
                return false;
              }

              const completed = new Date(
                item.completed_at,
              );

              return (
                !Number.isNaN(completed.getTime()) &&
                completed.getFullYear() ===
                  target.getFullYear() &&
                completed.getMonth() ===
                  target.getMonth()
              );
            },
          ).length,
        };
      },
    );

  const maxCombinedCompletion = Math.max(
    1,
    ...monthlyProjectCompletions.map(
      (month) => month.count,
    ),
    ...monthlyQuotationCompletions.map(
      (month) => month.count,
    ),
  );

  // --------------------------------------------------
  // Project dynamic field editor
  // --------------------------------------------------

  function renderProjectInput(
    column: ProjectColumn,
  ): ReactNode {
    const value =
      projectValues[column.id] || "";

    if (column.type === "serial") {
      return null;
    }

    if (column.type === "textarea") {
      return (
        <textarea
          rows={3}
          maxLength={5000}
          value={value}
          required={column.required}
          onChange={(event) =>
            updateProjectValue(
              column.id,
              event.target.value,
            )
          }
        />
      );
    }

    if (column.type === "select") {
      const historicalValue =
        value &&
        !column.options.includes(value);

      return (
        <select
          value={value}
          required={column.required}
          onChange={(event) =>
            updateProjectValue(
              column.id,
              event.target.value,
            )
          }
        >
          <option value="">
            Select {column.label}
          </option>

          {historicalValue && (
            <option value={value}>
              {value} (previous selection)
            </option>
          )}

          {column.options.map((option) => (
            <option
              key={option}
              value={option}
            >
              {option}
            </option>
          ))}
        </select>
      );
    }

    if (column.type === "employee") {
      const historicalEmployee =
        value &&
        !activeEmployees.some(
          (employee) =>
            String(employee.id) === value,
        );

      return (
        <select
          value={value}
          required={column.required}
          onChange={(event) =>
            updateProjectValue(
              column.id,
              event.target.value,
            )
          }
        >
          <option value="">
            Select Employee
          </option>

          {historicalEmployee && (
            <option value={value}>
              Previously selected Employee #{value}
            </option>
          )}

          {activeEmployees.map(
            (employee) => (
              <option
                key={employee.id}
                value={String(employee.id)}
              >
                {employee.full_name}
              </option>
            ),
          )}
        </select>
      );
    }

    return (
      <input
        type={
          column.type === "date"
            ? "date"
            : column.type === "number" ||
                column.type === "currency"
              ? "number"
              : "text"
        }
        min={
          column.type === "currency"
            ? 0
            : undefined
        }
        step={
          column.type === "number" ||
          column.type === "currency"
            ? "any"
            : undefined
        }
        maxLength={
          column.id === "project_name"
            ? 255
            : column.id === "location"
              ? 500
              : column.type === "text"
                ? 5000
                : undefined
        }
        required={column.required}
        value={value}
        onChange={(event) =>
          updateProjectValue(
            column.id,
            event.target.value,
          )
        }
      />
    );
  }

  // --------------------------------------------------
  // Main UI
  // --------------------------------------------------

  if (page === "Purchase Order") {
    return (
      <PurchaseOrderModule
        user={user}
        onBackToHome={() => navigate("/")}
      />
    );
  }

  return (
    <div
      style={{ display: "block", width: "100%", minWidth: 0 }}
      className={`shell admin-shell ${
        page === "Quotations" &&
        (quotationView === "create" ||
          quotationView === "editor")
          ? "quotation-editor-mode"
          : ""
      }`}
    >
      {false && (
      <aside
        className={`sidebar ${
          menuOpen ? "open" : ""
        }`}
      >
        <div className="brand">
          <span>
            <strong>AlphaNumeric</strong>
            <small>Quotation Studio</small>
          </span>
        </div>

        <div className="nav-items">
          {MENU.map(({ name, icon: Icon }) => (
            <div
              key={name}
              className="nav-group"
            >
              <button
                type="button"
                className={`nav-item ${
                  page === name ||
                  (name === "Projects" &&
                    [
                      "Project Details",
                      "Project Tasks",
                      "Project Quotations",
                    ].includes(page))
                    ? "active"
                    : ""
                }`}
                aria-expanded={
                  name === "Projects"
                    ? projectsExpanded
                    : name === "Quotations"
                      ? quotationsExpanded
                      : undefined
                }
                onClick={() => {
                  if (name === "Projects") {
                    const next = !projectsExpanded;
                    navigate("/projects");
                    setProjectsExpanded(next);
                    setQuotationsExpanded(false);
                  } else if (name === "Quotations") {
                    const next = !quotationsExpanded;
                    navigate("/quotations");
                    setQuotationsExpanded(next);
                    setProjectsExpanded(false);
                  } else {
                    setProjectsExpanded(false);
                    setQuotationsExpanded(false);
                    navigate(screenPath(name as Screen));
                  }
                }}
              >
                <Icon size={18} />
                <span className="nav-name">
                  {name}
                </span>

                {name === "Projects" &&
                  (projectsExpanded ? (
                    <ChevronDown size={15} />
                  ) : (
                    <ChevronRight size={15} />
                  ))}

                {name === "Quotations" &&
                  (quotationsExpanded ? (
                    <ChevronDown size={15} />
                  ) : (
                    <ChevronRight size={15} />
                  ))}
              </button>

              {name === "Projects" &&
                projectsExpanded && (
                  <div className="nav-project-list">
                    {projectsError && (
                      <span className="nav-project-message">
                        Projects unavailable
                      </span>
                    )}

                    {!projectsLoading &&
                      !projectsError &&
                      projects.length === 0 && (
                        <span className="nav-project-message">
                          No projects yet
                        </span>
                      )}

                    {projects.map((project) => (
                      <button
                        key={project.id}
                        type="button"
                        className={`nav-project-link ${
                          selectedProjectId ===
                          project.id
                            ? "selected"
                            : ""
                        }`}
                        title={project.name}
                        onClick={() =>
                          navigate(
                            `/projects/${project.id}`,
                          )
                        }
                      >
                        <span className="nav-project-dot" />
                        <span className="nav-project-name">
                          {project.name}
                        </span>
                      </button>
                    ))}

                    <button
                      type="button"
                      className={`nav-manage-link ${
                        page === "Projects"
                          ? "selected"
                          : ""
                      }`}
                      onClick={() =>
                        navigate("/projects")
                      }
                    >
                      <Plus size={14} />
                      Manage / Add project
                    </button>
                  </div>
                )}

              {name === "Quotations" &&
                quotationsExpanded && (
                  <div className="nav-project-list quotation-nav-list">
                    <button
                      type="button"
                      className="nav-manage-link"
                      onClick={() =>
                        handleQuotationView(
                          "select-category",
                        )
                      }
                    >
                      <Plus size={14} />
                      Create quotation
                    </button>

                    <span className="quotation-nav-label">
                      EXISTING QUOTATIONS
                    </span>

                    {quotationItems.length === 0 && (
                      <span className="nav-project-message">
                        No quotations found
                      </span>
                    )}

                    {quotationItems.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        className={`nav-project-link ${
                          page === "Quotations" &&
                          quotationId === item.id
                            ? "selected"
                            : ""
                        }`}
                        title={`${item.number} • ${item.title}`}
                        onClick={() =>
                          handleQuotationView(
                            "detail",
                            item.id,
                          )
                        }
                      >
                        <span className="nav-project-dot" />
                        <span className="quotation-nav-entry">
                          <strong>
                            {item.number === "No number"
                              ? item.title
                              : item.number}
                          </strong>

                          {item.number !== "No number" && (
                            <small>{item.title}</small>
                          )}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
            </div>
          ))}
        </div>
      </aside>
      )}

      {false && menuOpen && (
        <button
          type="button"
          className="overlay"
          aria-label="Close menu"
          onClick={() => setMenuOpen(false)}
        />
      )}

      <section
        className="workarea"
        style={{ width: "100%", minWidth: 0, marginLeft: 0 }}
      >
        <header className="topbar">
          <div className="top-left quotation-header-left">
            <button
              type="button"
              className="menu-button"
              disabled
              hidden
              style={{ display: "none" }}
              aria-label="Open menu"
              onClick={() => setMenuOpen(true)}
            >
              <Menu size={22} />
            </button>

            {window.parent !== window && (
              <button
                type="button"
                className="secondary"
                onClick={handleGlobalBack}
              >
                <ArrowLeft size={16} aria-hidden="true" />
                Back
              </button>
            )}

            <span>
              {[
                "Project Details",
                "Project Tasks",
                "Project Quotations",
              ].includes(page)
                ? "Projects"
                : page === "Dashboard"
                  ? "Workspace"
                  : page}
            </span>
          </div>

          <div className="notification-header-actions">
            {(user.role === "admin" ||
              user.role === "super_admin") && (
              <button
                type="button"
                className="secondary"
                onClick={() =>
                  navigate(
                    page === "Employees"
                      ? "/quotations"
                      : "/employees",
                  )
                }
              >
                {page === "Employees"
                  ? "← Back to Quotations"
                  : "User Management"}
              </button>
            )}

            <ProfileMenu
              name={user.full_name}
              email={profileEmail}
            />
          </div>
        </header>

        <main className="content">
          {page === "Project Details" ? (
            <div className="project-page-header">
              <button
                type="button"
                className="project-back-link"
                onClick={() =>
                  navigate("/projects")
                }
              >
                ← All projects
              </button>

              <div className="project-page-heading-row">
                <div>
                  <h1>
                    {selectedProject?.name ||
                      "Project"}
                  </h1>

                  <div className="project-page-meta">
                    <span>
                      {selectedProject?.location ||
                        ""}
                    </span>

                    {selectedProject && (
                      <span className="project-stage">
                        {getProjectValue(
                          selectedProject,
                          "status",
                        ) ||
                          STAGE_LABELS[
                            selectedProject.stage
                          ]}
                      </span>
                    )}
                  </div>
                </div>

                {selectedProject && (
                  <button
                    type="button"
                    className="secondary"
                    onClick={() =>
                      startEditingProject(
                        selectedProject,
                      )
                    }
                  >
                    Edit project
                  </button>
                )}
              </div>
            </div>
          ) : page === "Dashboard" ||
            page === "Quotations" ||
            page === "Projects" ||
            page === "Pingo Screens" ? null : (
            <div className="pageheading">
              <h1>
                {page === "Project Tasks"
                  ? `${selectedProject?.name || "Project"} / Tasks`
                  : page}
              </h1>
            </div>
          )}

          {page === "Pingo Screens" ? (
            <OriginalPingoScreensFrame onBack={() => navigate("/")} />
          ) : page === "Dashboard" ? (
            <>
              <div className="overview-heading">
                <h1>Dashboard</h1>

                <button
                  type="button"
                  className="overview-action"
                  onClick={() => {
                    navigate("/projects");
                    openNewProjectForm();
                  }}
                >
                  <Plus size={17} />
                  Add project
                </button>
              </div>

              {projectsError && (
                <p
                  className="users-error"
                  role="alert"
                >
                  {projectsError}
                </p>
              )}

              <section
                className="company-overview"
                aria-label="Company performance"
              >
                <div className="company-stat">
                  <span>Total projects</span>
                  <strong>
                    {projectsLoading
                      ? "…"
                      : projectCounts.total}
                  </strong>
                </div>

                <div className="company-stat">
                  <span>Completed projects</span>
                  <strong>
                    {projectsLoading
                      ? "…"
                      : projectCounts.completed}
                  </strong>
                </div>

                <div className="company-stat">
                  <span>Total quotations</span>
                  <strong>
                    {quotationError
                      ? "—"
                      : quotationLoading
                        ? "…"
                        : quotationTotals.total}
                  </strong>
                </div>

                <div className="company-stat">
                  <span>Completed quotations</span>
                  <strong>
                    {quotationError
                      ? "—"
                      : quotationLoading
                        ? "…"
                        : quotationTotals.completed}
                  </strong>
                </div>
              </section>

              <section aria-label="Application modules">
                <div className="project-section-label">
                  Modules
                </div>
                <div className="project-module-grid project-module-grid-clean">
                  <button
                    type="button"
                    className="project-module-card project-module-main"
                    onClick={() => navigate("/purchase-orders")}
                  >
                    <div className="module-icon">
                      <ShoppingCart size={21} />
                    </div>
                    <strong>Purchase-Order</strong>
                    <span>Create and manage supplier purchase orders</span>
                    <b>Create Purchase Order →</b>
                  </button>
                </div>
              </section>

              {quotationError && (
                <p
                  className="users-error"
                  role="alert"
                >
                  Quotation statistics unavailable:
                  {" "}
                  {quotationError}
                </p>
              )}

              <section className="panel combined-chart">
                <header className="combined-chart-heading">
                  <h2>Monthly completions</h2>

                  <div className="combined-chart-legend">
                    <span className="legend-project">
                      Projects
                    </span>
                    <span className="legend-quotation">
                      Quotations
                    </span>
                  </div>
                </header>

                <div className="combined-months">
                  {monthlyProjectCompletions.map(
                    (month, index) => (
                      <div
                        className="combined-month"
                        key={month.key}
                      >
                        <div className="combined-bars">
                          <div
                            className="combined-bar project"
                            title={`${month.count} completed projects`}
                            style={{
                              height: `${
                                (month.count /
                                  maxCombinedCompletion) *
                                100
                              }%`,
                            }}
                          />

                          <div
                            className="combined-bar quotation"
                            title={`${monthlyQuotationCompletions[index].count} completed quotations`}
                            style={{
                              height: quotationCompletionTracking
                                ? `${
                                    (monthlyQuotationCompletions[
                                      index
                                    ].count /
                                      maxCombinedCompletion) *
                                    100
                                  }%`
                                : "0%",
                            }}
                          />
                        </div>

                        <span>{month.label}</span>
                        <small>
                          {month.count} /{" "}
                          {quotationCompletionTracking
                            ? monthlyQuotationCompletions[
                                index
                              ].count
                            : "—"}
                        </small>
                      </div>
                    ),
                  )}
                </div>

                {!hasCompletionDates && (
                  <p className="analytics-footnote">
                    Project completion dates are
                    unavailable from the API.
                  </p>
                )}
              </section>

              <div className="analytics-layout">
                <section className="analytics-panel analytics-tasks">
                  <header className="analytics-panel-heading">
                    <h2>Task status</h2>

                    <div className="analytics-panel-symbol">
                      <Activity size={20} />
                    </div>
                  </header>

                  {overviewTasksError ? (
                    <div className="analytics-message">
                      Task analytics unavailable:
                      {" "}
                      {overviewTasksError}
                    </div>
                  ) : overviewTasksLoading ? (
                    <div className="analytics-message">
                      Loading task statistics…
                    </div>
                  ) : (
                    <>
                      <div className="analytics-task-body">
                        <div
                          className="analytics-donut"
                          style={{
                            background:
                              donutBackground,
                          }}
                        >
                          <div className="analytics-donut-hole">
                            <strong>
                              {taskCounts.total}
                            </strong>
                            <span>Total tasks</span>
                          </div>
                        </div>

                        <div className="analytics-legend">
                          {taskSlices.map(
                            (slice) => (
                              <div
                                className="analytics-legend-row"
                                key={slice.label}
                              >
                                <span className="analytics-legend-key">
                                  <i
                                    style={{
                                      backgroundColor:
                                        slice.color,
                                    }}
                                  />
                                  {slice.label}
                                </span>

                                <strong>
                                  {slice.count}
                                </strong>
                              </div>
                            ),
                          )}
                        </div>
                      </div>

                      <div className="analytics-task-footer">
                        <div>
                          <span>To complete</span>
                          <strong>
                            {tasksRemaining}
                          </strong>
                        </div>

                        <div
                          className={
                            taskCounts.overdue
                              ? "analytics-attention"
                              : ""
                          }
                        >
                          <span>
                            <Flag size={13} />
                            Overdue updates
                          </span>

                          <strong>
                            {taskCounts.overdue}
                          </strong>
                        </div>
                      </div>
                    </>
                  )}
                </section>
              </div>
            </>
          ) : page === "Projects" ? (
            <div className="module-page">
              <div className="module-overview-heading">
                <h1>Projects</h1>
              </div>

              <section className="module-stats">
                <div>
                  <span>Total</span>
                  <strong>
                    {projectCounts.total}
                  </strong>
                </div>

                <div>
                  <span>Completed</span>
                  <strong>
                    {projectCounts.completed}
                  </strong>
                </div>

                <div>
                  <span>In progress</span>
                  <strong>
                    {projectCounts.inProgress}
                  </strong>
                </div>

                <div>
                  <span>Pending</span>
                  <strong>
                    {projectCounts.pending}
                  </strong>
                </div>

                <div>
                  <span>Follow-up</span>
                  <strong>
                    {
                      projects.filter(
                        (project) =>
                          project.stage ===
                          "follow_up",
                      ).length
                    }
                  </strong>
                </div>
              </section>

              <section className="panel projects-panel">
                <div className="panel-title">
                  <div>
                    <h2>
                      All projects{" "}
                      <span>
                        ({projects.length})
                      </span>
                    </h2>
                  </div>

                  <div className="users-actions">
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => {
                        if (columnsOpen) {
                          closeColumnEditor();
                        } else {
                          openColumnEditor();
                        }
                      }}
                    >
                      <Settings size={15} />
                      Customize Columns
                    </button>

                    <button
                      type="button"
                      className="secondary"
                      disabled={
                        projectsLoading ||
                        projectSaving
                      }
                      onClick={() =>
                        void loadProjects()
                      }
                    >
                      <RefreshCw size={15} />
                      Refresh
                    </button>

                    <button
                      type="button"
                      disabled={projectSaving}
                      onClick={() => {
                        if (projectFormOpen) {
                          resetProjectForm();
                        } else {
                          openNewProjectForm();
                        }
                      }}
                    >
                      <Plus size={16} />
                      {projectFormOpen
                        ? "Close form"
                        : "Create project"}
                    </button>
                  </div>
                </div>

                {projectNotice && (
                <p className="users-notice" role="status">
                  {projectNotice}
                </p>
              )}

              {columnNotice && (
                  <p
                    className="users-notice"
                    role="status"
                  >
                    {columnNotice}
                  </p>
                )}

                {columnError && (
                  <p
                    className="users-error"
                    role="alert"
                  >
                    {columnError}
                  </p>
                )}

                {projectsError && (
                  <p
                    className="users-error"
                    role="alert"
                  >
                    {projectsError}
                  </p>
                )}

                {usersError && (
                  <p
                    className="users-error"
                    role="alert"
                  >
                    Employee list unavailable:
                    {" "}
                    {usersError}
                  </p>
                )}

                {/* Column customization */}
                {columnsOpen && (
                  <div
                    style={{
                      border:
                        "1px solid #dce4ef",
                      borderRadius: 12,
                      padding: 18,
                      marginBottom: 20,
                      background: "#f8fafc",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent:
                          "space-between",
                        alignItems: "center",
                        gap: 10,
                      }}
                    >
                      <div>
                        <h3>
                          Customize Project Columns
                        </h3>

                        <p className="user-form-note">
                          Rename headings, reorder,
                          hide, archive, or restore
                          columns. Changes apply
                          across all projects.
                        </p>
                      </div>
                    </div>

                    {columnDraft.map(
                      (column, index) => (
                        <div
                          key={column.id}
                          style={{
                            background: "#fff",
                            border:
                              "1px solid #e2e8f0",
                            borderRadius: 10,
                            padding: 12,
                            marginTop: 10,
                            opacity:
                              column.active
                                ? 1
                                : 0.65,
                          }}
                        >
                          <div
                            style={{
                              display: "flex",
                              gap: 10,
                              alignItems: "center",
                              flexWrap: "wrap",
                            }}
                          >
                            <div
                              style={{
                                display: "flex",
                                gap: 4,
                              }}
                            >
                              <button
                                type="button"
                                className="secondary"
                                aria-label={`Move ${column.label} up`}
                                disabled={
                                  index === 0
                                }
                                onClick={() =>
                                  moveColumn(
                                    index,
                                    -1,
                                  )
                                }
                              >
                                <ArrowUp size={15} />
                              </button>

                              <button
                                type="button"
                                className="secondary"
                                aria-label={`Move ${column.label} down`}
                                disabled={
                                  index ===
                                  columnDraft.length -
                                    1
                                }
                                onClick={() =>
                                  moveColumn(
                                    index,
                                    1,
                                  )
                                }
                              >
                                <ArrowDown size={15} />
                              </button>
                            </div>

                            <input
                              aria-label={`Name for ${column.label}`}
                              value={column.label}
                              maxLength={100}
                              disabled={
                                !column.active
                              }
                              onChange={(event) =>
                                updateColumn(
                                  column.id,
                                  {
                                    label:
                                      event.target
                                        .value,
                                  },
                                )
                              }
                              style={{
                                flex: "1 1 200px",
                                minWidth: 160,
                              }}
                            />

                            <span
                              style={{
                                color: "#64748b",
                                fontSize: 12,
                              }}
                            >
                              {column.type}
                            </span>

                            <label
                              style={{
                                display: "flex",
                                alignItems: "center",
                                gap: 5,
                              }}
                            >
                              <input
                                type="checkbox"
                                checked={
                                  column.visible
                                }
                                disabled={
                                  !column.active
                                }
                                onChange={(
                                  event,
                                ) =>
                                  updateColumn(
                                    column.id,
                                    {
                                      visible:
                                        event
                                          .target
                                          .checked,
                                    },
                                  )
                                }
                              />
                              Show
                            </label>

                            {column.type ===
                              "select" &&
                              column.active && (
                                <button
                                  type="button"
                                  className="secondary"
                                  onClick={() =>
                                    editDropdownChoices(
                                      column,
                                    )
                                  }
                                >
                                  Edit Options
                                </button>
                              )}

                            {column.active ? (
                              <button
                                type="button"
                                className="secondary"
                                disabled={
                                  column.id ===
                                  "project_name"
                                }
                                onClick={() =>
                                  archiveColumn(
                                    column,
                                  )
                                }
                              >
                                Archive
                              </button>
                            ) : (
                              <button
                                type="button"
                                className="secondary"
                                onClick={() =>
                                  updateColumn(
                                    column.id,
                                    {
                                      active: true,
                                      visible: true,
                                    },
                                  )
                                }
                              >
                                <RotateCcw
                                  size={14}
                                />
                                Restore
                              </button>
                            )}
                          </div>

                          {column.type ===
                            "select" && (
                            <small
                              style={{
                                color:
                                  "#64748b",
                              }}
                            >
                              Choices:{" "}
                              {column.options.join(
                                ", ",
                              )}
                            </small>
                          )}
                        </div>
                      ),
                    )}

                    <div
                      style={{
                        border:
                          "1px dashed #94a3b8",
                        borderRadius: 10,
                        padding: 16,
                        marginTop: 18,
                      }}
                    >
                      <h4>Add New Column</h4>

                      <div className="user-form-grid">
                        <label>
                          Column Name
                          <input
                            value={
                              newColumnLabel
                            }
                            maxLength={100}
                            placeholder="e.g. Architect Name"
                            onChange={(
                              event,
                            ) =>
                              setNewColumnLabel(
                                event.target
                                  .value,
                              )
                            }
                          />
                        </label>

                        <label>
                          Column Type
                          <select
                            value={
                              newColumnType
                            }
                            onChange={(
                              event,
                            ) =>
                              setNewColumnType(
                                event.target
                                  .value as ProjectColumnType,
                              )
                            }
                          >
                            {COLUMN_TYPES.map(
                              (type) => (
                                <option
                                  key={
                                    type.value
                                  }
                                  value={
                                    type.value
                                  }
                                >
                                  {type.label}
                                </option>
                              ),
                            )}
                          </select>
                        </label>

                        {newColumnType ===
                          "select" && (
                          <label>
                            Dropdown Options
                            <input
                              value={
                                newColumnOptions
                              }
                              placeholder="Option 1, Option 2"
                              onChange={(
                                event,
                              ) =>
                                setNewColumnOptions(
                                  event.target
                                    .value,
                                )
                              }
                            />
                          </label>
                        )}
                      </div>

                      <div
                        style={{
                          display: "flex",
                          gap: 14,
                          flexWrap: "wrap",
                          marginTop: 12,
                          alignItems: "center",
                        }}
                      >
                        <label>
                          <input
                            type="checkbox"
                            checked={
                              newColumnRequired
                            }
                            onChange={(
                              event,
                            ) =>
                              setNewColumnRequired(
                                event.target
                                  .checked,
                              )
                            }
                          />
                          Required
                        </label>

                        <label>
                          <input
                            type="checkbox"
                            checked={
                              newColumnVisible
                            }
                            onChange={(
                              event,
                            ) =>
                              setNewColumnVisible(
                                event.target
                                  .checked,
                              )
                            }
                          />
                          Show in Table
                        </label>

                        <button
                          type="button"
                          onClick={addColumn}
                        >
                          <Plus size={15} />
                          Add Column
                        </button>
                      </div>
                    </div>

                    <div
                      className="user-form-footer"
                    >
                      <button
                        type="button"
                        className="secondary"
                        onClick={
                          closeColumnEditor
                        }
                        disabled={columnSaving}
                      >
                        Cancel
                      </button>

                      <button
                        type="button"
                        disabled={
                          columnSaving
                        }
                        onClick={() =>
                          void saveColumns()
                        }
                      >
                        {columnSaving
                          ? "Saving…"
                          : "Save Columns"}
                      </button>
                    </div>
                  </div>
                )}

                {/* Create / Edit project */}
                {projectFormOpen && (
                  <form
                    className="user-form"
                    onSubmit={(event) =>
                      void saveProject(event)
                    }
                  >
                    <h3>
                      {editingProjectId === null
                        ? "Create Project"
                        : `Edit Project #${editingProjectId}`}
                    </h3>

                    <p className="user-form-note">
                      Enter the project
                      information. Only fields
                      marked as required must
                      be filled. Coordinator
                      and Assignee are selected
                      from existing employees.
                    </p>

                    <div className="user-form-grid">
                      {activeColumns
                        .filter(
                          (column) =>
                            column.type !==
                            "serial",
                        )
                        .map((column) => (
                          <label
                            key={column.id}
                          >
                            {column.label}
                            {column.required
                              ? " *"
                              : ""}
                            {renderProjectInput(
                              column,
                            )}
                          </label>
                        ))}
                    </div>

                    <fieldset className="project-members">
                      <legend>
                        Project Workers
                        <span> (optional)</span>
                      </legend>

                      <p className="user-form-note">
                        Select employees who
                        belong to this project.
                        Coordinator task
                        assignment permissions
                        will be added in the
                        next phase.
                      </p>

                      {usersLoading ? (
                        <p>
                          Loading employees…
                        </p>
                      ) : activeEmployees.length ===
                        0 ? (
                        <p>
                          No active employees
                          found.
                        </p>
                      ) : (
                        <div className="project-member-grid">
                          {activeEmployees.map(
                            (person) => (
                              <label
                                key={
                                  person.id
                                }
                                className="project-member"
                              >
                                <input
                                  type="checkbox"
                                  checked={
                                    memberIds.includes(
                                      person.id,
                                    ) ||
                                    getSelectedEmployeeIds().includes(
                                      person.id,
                                    )
                                  }
                                  disabled={
                                    projectSaving ||
                                    getSelectedEmployeeIds().includes(
                                      person.id,
                                    )
                                  }
                                  onChange={() =>
                                    toggleProjectMember(
                                      person.id,
                                    )
                                  }
                                />

                                <span>
                                  <strong>
                                    {
                                      person.full_name
                                    }
                                  </strong>
                                  <small>
                                    Employee
                                  </small>
                                </span>
                              </label>
                            ),
                          )}
                        </div>
                      )}
                    </fieldset>

                    <div className="user-form-footer">
                      <button
                        type="button"
                        className="secondary"
                        disabled={
                          projectSaving
                        }
                        onClick={
                          resetProjectForm
                        }
                      >
                        Cancel
                      </button>

                      <button
                        type="submit"
                        disabled={
                          projectSaving ||
                          usersLoading ||
                          projectsLoading
                        }
                      >
                        {projectSaving
                          ? "Saving…"
                          : editingProjectId ===
                              null
                            ? "Create Project"
                            : "Save Project"}
                      </button>
                    </div>
                  </form>
                )}

                {/* Dynamic projects table */}
                {projectsLoading ? (
                  <div className="users-state">
                    Loading projects…
                  </div>
                ) : (
                  <div className="user-table-wrap">
                    <table className="user-table">
                      <thead>
                        <tr>
                          {visibleColumns.map(
                            (column) => (
                              <th
                                key={
                                  column.id
                                }
                              >
                                {
                                  column.label
                                }
                              </th>
                            ),
                          )}
                          <th>Actions</th>
                        </tr>
                      </thead>

                      <tbody>
                        {projects.length ? (
                          projects.map(
                            (
                              project,
                              index,
                            ) => (
                              <tr
                                key={
                                  project.id
                                }
                              >
                                {visibleColumns.map(
                                  (
                                    column,
                                  ) => (
                                    <td
                                      key={
                                        column.id
                                      }
                                    >
                                      {formatProjectCell(
                                        project,
                                        column,
                                        users,
                                        index +
                                          1,
                                        () =>
                                          navigate(
                                            `/projects/${project.id}`,
                                          ),
                                      )}
                                    </td>
                                  ),
                                )}

                                <td>
                                  <div className="project-row-actions">
                                    <button
                                      type="button"
                                      className="secondary"
                                      onClick={() =>
                                        navigate(
                                          `/projects/${project.id}`,
                                        )
                                      }
                                    >
                                      View
                                    </button>

                                    <button
                                      type="button"
                                      disabled={
                                        projectSaving
                                      }
                                      onClick={() =>
                                        startEditingProject(
                                          project,
                                        )
                                      }
                                    >
                                      Edit
                                    </button>
                                  </div>
                                </td>
                              </tr>
                            ),
                          )
                        ) : (
                          <tr>
                            <td
                              colSpan={
                                visibleColumns.length +
                                1
                              }
                              className="users-state"
                            >
                              No projects yet.
                              Click Create
                              Project to add one.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            </div>
          ) : page === "Project Details" ? (
            <>
              {projectsLoading ? (
                <section className="panel users-state">
                  Loading project…
                </section>
              ) : projectsError ? (
                <p className="users-error">
                  {projectsError}
                </p>
              ) : !selectedProject ? (
                <section className="panel empty">
                  Project not found.
                  <button
                    type="button"
                    onClick={() =>
                      navigate("/projects")
                    }
                  >
                    Back to Projects
                  </button>
                </section>
              ) : (
                <>
                  <section className="panel project-info-panel">
                    <div className="project-summary-grid">
                      <div className="project-summary-stat">
                        <span>
                          Project owner
                        </span>
                        <strong>
                          {selectedProject.project_manager_name ||
                            "—"}
                        </strong>
                      </div>

                      <div className="project-summary-stat">
                        <span>
                          Completion
                        </span>
                        <strong>
                          {selectedProject.completion_percentage}
                          %
                        </strong>

                        <div className="project-summary-progress">
                          <span
                            style={{
                              width: `${selectedProject.completion_percentage}%`,
                            }}
                          />
                        </div>
                      </div>

                      <div className="project-summary-stat">
                        <span>
                          Team members
                        </span>
                        <strong>
                          {
                            selectedProject.members
                              .length
                          }
                        </strong>
                      </div>
                    </div>

                    <div
                      style={{
                        padding: 20,
                        borderTop:
                          "1px solid #e7ecf3",
                      }}
                    >
                      <h3>
                        Project Information
                      </h3>

                      <div
                        style={{
                          display: "grid",
                          gridTemplateColumns:
                            "repeat(auto-fit, minmax(170px, 1fr))",
                          gap: 16,
                          marginTop: 14,
                        }}
                      >
                        {activeColumns
                          .filter(
                            (column) =>
                              column.type !==
                              "serial",
                          )
                          .map((column) => (
                            <div
                              key={
                                column.id
                              }
                            >
                              <small
                                style={{
                                  color:
                                    "#64748b",
                                }}
                              >
                                {
                                  column.label
                                }
                              </small>

                              <strong
                                style={{
                                  display:
                                    "block",
                                  whiteSpace:
                                    "pre-wrap",
                                  overflowWrap:
                                    "anywhere",
                                }}
                              >
                                {formatProjectCell(
                                  selectedProject,
                                  column,
                                  users,
                                  1,
                                  () => {},
                                )}
                              </strong>
                            </div>
                          ))}
                      </div>
                    </div>

                    <div className="project-team-strip">
                      <span className="project-team-label">
                        Team
                      </span>

                      <div className="project-team">
                        {selectedProject.members
                          .length ? (
                          selectedProject.members.map(
                            (member) => (
                              <span
                                key={
                                  member.id
                                }
                              >
                                {
                                  member.full_name
                                }
                              </span>
                            ),
                          )
                        ) : (
                          <span>
                            No members assigned
                          </span>
                        )}
                      </div>
                    </div>
                  </section>

                  <div className="project-section-label">
                    Project tools
                  </div>

                  <div className="project-module-grid project-module-grid-clean">
                    <button
                      type="button"
                      className="project-module-card project-module-main"
                      onClick={() =>
                        navigate(
                          `/projects/${selectedProject.id}/tasks`,
                        )
                      }
                    >
                      <div className="module-icon">
                        <FolderKanban
                          size={22}
                        />
                      </div>

                      <strong>
                        Tasks
                      </strong>
                      <b>
                        Open tasks →
                      </b>
                    </button>

                    {(
                      [
                        "Materials & BOQ",
                        "Delivery Challans",
                        "Documents",
                      ] as const
                    ).map((label) => (
                      <div
                        className="project-module-card project-module-disabled"
                        key={label}
                      >
                        <div className="module-icon">
                          <FileText
                            size={21}
                          />
                        </div>

                        <strong>
                          {label}
                        </strong>

                        <span>
                          Not yet available
                        </span>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </>
          ) : page === "Project Quotations" ? (
            selectedProject ? (
              <ProjectQuotationsPanel
                projectId={
                  selectedProject.id
                }
                projectName={
                  selectedProject.name
                }
                onBack={() =>
                  navigate(
                    `/projects/${selectedProject.id}`,
                  )
                }
                onOpen={(id) =>
                  handleQuotationView(
                    "detail",
                    id,
                  )
                }
              />
            ) : projectsLoading ? (
              <section className="panel users-state">
                Loading project…
              </section>
            ) : (
              <section className="panel empty">
                Project not found.
              </section>
            )
          ) : page === "Project Tasks" ? (
            <>
              <div className="route-breadcrumb">
                <button
                  type="button"
                  onClick={() =>
                    navigate("/projects")
                  }
                >
                  Projects
                </button>

                <span>/</span>

                <button
                  type="button"
                  onClick={() =>
                    navigate(
                      `/projects/${selectedProjectId}`,
                    )
                  }
                >
                  {selectedProject?.name ||
                    "Project"}
                </button>

                <span>/</span>
                <strong>Tasks</strong>
              </div>

              {!selectedProject ? (
                <section className="panel empty">
                  Project not found.
                </section>
              ) : (
                <section className="panel task-page-panel">
                  <div className="task-section">
                    <div className="task-section-heading">
                      <h4>
                        Project tasks
                        ({tasks.length})
                      </h4>

                      <div className="users-actions">
                        <button
                          type="button"
                          className="secondary"
                          disabled={
                            tasksLoading ||
                            taskSaving
                          }
                          onClick={() =>
                            void loadTasks(
                              selectedProject.id,
                            )
                          }
                        >
                          Refresh tasks
                        </button>

                        <button
                          type="button"
                          disabled={
                            taskSaving
                          }
                          onClick={() => {
                            if (
                              taskFormOpen
                            ) {
                              resetTaskForm();
                            } else {
                              resetTaskForm();
                              setTaskFormOpen(
                                true,
                              );
                            }
                          }}
                        >
                          {taskFormOpen
                            ? "Close form"
                            : "+ Create task"}
                        </button>
                      </div>
                    </div>

                    {taskNotice && (
                      <p className="users-notice">
                        {taskNotice}
                      </p>
                    )}

                    {tasksError && (
                      <p className="users-error">
                        {tasksError}
                      </p>
                    )}

                    {taskFormOpen && (
                      <form
                        className="user-form task-form"
                        onSubmit={(
                          event,
                        ) =>
                          void saveTask(
                            event,
                          )
                        }
                      >
                        <h3>
                          {editingTaskId ===
                          null
                            ? "Create task"
                            : "Edit task"}
                        </h3>

                        <div className="user-form-grid">
                          <label>
                            Task title
                            <input
                              required
                              minLength={2}
                              maxLength={255}
                              value={
                                taskTitle
                              }
                              onChange={(
                                event,
                              ) =>
                                setTaskTitle(
                                  event.target
                                    .value,
                                )
                              }
                            />
                          </label>

                          <label>
                            Assign employee
                            <select
                              required
                              value={
                                taskAssignee ??
                                ""
                              }
                              onChange={(
                                event,
                              ) =>
                                setTaskAssignee(
                                  event.target
                                    .value
                                    ? Number(
                                        event
                                          .target
                                          .value,
                                      )
                                    : null,
                                )
                              }
                            >
                              <option value="">
                                Select project
                                team member
                              </option>

                              {currentProjectMembers.map(
                                (
                                  member,
                                ) => (
                                  <option
                                    key={
                                      member.id
                                    }
                                    value={
                                      member.id
                                    }
                                  >
                                    {
                                      member.full_name
                                    }
                                  </option>
                                ),
                              )}
                            </select>
                          </label>

                          <label>
                            Priority
                            <select
                              value={
                                taskPriority
                              }
                              onChange={(
                                event,
                              ) =>
                                setTaskPriority(
                                  event.target
                                    .value as TaskPriority,
                                )
                              }
                            >
                              <option value="low">
                                Low
                              </option>
                              <option value="medium">
                                Medium
                              </option>
                              <option value="high">
                                High
                              </option>
                              <option value="urgent">
                                Urgent
                              </option>
                            </select>
                          </label>

                          <label>
                            Deadline
                            <input
                              type="datetime-local"
                              value={
                                taskDueDate
                              }
                              onChange={(
                                event,
                              ) =>
                                setTaskDueDate(
                                  event.target
                                    .value,
                                )
                              }
                            />
                          </label>

                          {editingTaskId !==
                            null && (
                            <label>
                              Status
                              <select
                                value={
                                  taskStatus
                                }
                                onChange={(
                                  event,
                                ) =>
                                  setTaskStatus(
                                    event.target
                                      .value as TaskStatus,
                                  )
                                }
                              >
                                <option value="pending">
                                  Pending
                                </option>
                                <option value="in_progress">
                                  In Progress
                                </option>
                                <option value="completed">
                                  Completed
                                </option>
                              </select>
                            </label>
                          )}

                          <label className="task-full-width">
                            Description
                            <textarea
                              rows={3}
                              value={
                                taskDescription
                              }
                              onChange={(
                                event,
                              ) =>
                                setTaskDescription(
                                  event.target
                                    .value,
                                )
                              }
                            />
                          </label>
                        </div>

                        <p className="user-form-note">
                          Completed status
                          requires 100%
                          recorded progress.
                        </p>

                        <div className="user-form-footer">
                          <button
                            type="button"
                            className="secondary"
                            disabled={
                              taskSaving
                            }
                            onClick={
                              resetTaskForm
                            }
                          >
                            Cancel
                          </button>

                          <button
                            type="submit"
                            disabled={
                              taskSaving ||
                              taskAssignee ===
                                null
                            }
                          >
                            {taskSaving
                              ? "Saving…"
                              : editingTaskId ===
                                  null
                                ? "Create task"
                                : "Save task"}
                          </button>
                        </div>
                      </form>
                    )}

                    {tasksLoading ? (
                      <div className="users-state">
                        Loading tasks…
                      </div>
                    ) : (
                      <div className="user-table-wrap">
                        <table className="user-table">
                          <thead>
                            <tr>
                              <th>Task</th>
                              <th>
                                Assigned to
                              </th>
                              <th>
                                Priority
                              </th>
                              <th>
                                Status
                              </th>
                              <th>
                                Progress
                              </th>
                              <th>
                                Deadline
                              </th>
                              <th>
                                Actions
                              </th>
                            </tr>
                          </thead>

                          <tbody>
                            {tasks.length ? (
                              tasks.map(
                                (
                                  task,
                                ) => (
                                  <tr
                                    key={
                                      task.id
                                    }
                                  >
                                    <td>
                                      <strong>
                                        {
                                          task.title
                                        }
                                      </strong>

                                      {isTaskOverdue(
                                        task,
                                        flagClock,
                                      ) && (
                                        <span className="task-overdue-flag">
                                          <Flag
                                            size={
                                              13
                                            }
                                          />
                                          Update
                                          overdue
                                        </span>
                                      )}
                                    </td>

                                    <td>
                                      {task.assigned_to_name ||
                                        "—"}
                                    </td>
                                    <td>
                                      {
                                        task.priority
                                      }
                                    </td>
                                    <td>
                                      {taskStatusLabel(
                                        task.status,
                                      )}
                                    </td>
                                    <td>
                                      {
                                        task.progress_percentage
                                      }
                                      %
                                    </td>
                                    <td>
                                      {formatTaskDate(
                                        task.due_date,
                                      )}
                                    </td>

                                    <td>
                                      <div className="project-row-actions">
                                        <button
                                          type="button"
                                          className="secondary"
                                          onClick={() => {
                                            setSelectedTaskId(
                                              selectedTaskId ===
                                                task.id
                                                ? null
                                                : task.id,
                                            );
                                            setUpdatePercent(
                                              task.progress_percentage,
                                            );
                                            setUpdateNote(
                                              "",
                                            );
                                          }}
                                        >
                                          {selectedTaskId ===
                                          task.id
                                            ? "Hide"
                                            : "Progress"}
                                        </button>

                                        <button
                                          type="button"
                                          disabled={
                                            taskSaving
                                          }
                                          onClick={() =>
                                            editTask(
                                              task,
                                            )
                                          }
                                        >
                                          Edit
                                        </button>
                                      </div>
                                    </td>
                                  </tr>
                                ),
                              )
                            ) : (
                              <tr>
                                <td
                                  colSpan={7}
                                  className="users-state"
                                >
                                  No tasks yet.
                                </td>
                              </tr>
                            )}
                          </tbody>
                        </table>
                      </div>
                    )}

                    {selectedTask && (
                      <div className="task-progress-panel">
                        <h4>
                          {selectedTask.title}
                          {" — "}
                          Progress history
                        </h4>

                        <p className="user-form-note">
                          Assigned to{" "}
                          {selectedTask.assigned_to_name ||
                            "Unknown employee"}
                          {" · "}
                          {
                            selectedTask.progress_percentage
                          }
                          % complete
                        </p>

                        {selectedTask.status !==
                          "completed" && (
                          <form
                            className="task-progress-form"
                            onSubmit={(
                              event,
                            ) =>
                              void submitTaskProgress(
                                event,
                              )
                            }
                          >
                            <label>
                              Progress percentage
                              <input
                                type="number"
                                min={
                                  selectedTask.progress_percentage
                                }
                                max={100}
                                step={1}
                                required
                                value={
                                  updatePercent
                                }
                                onChange={(
                                  event,
                                ) =>
                                  setUpdatePercent(
                                    Number(
                                      event.target
                                        .value,
                                    ),
                                  )
                                }
                              />
                            </label>

                            <label className="task-progress-note">
                              Progress note
                              <textarea
                                rows={2}
                                required
                                maxLength={5000}
                                value={
                                  updateNote
                                }
                                onChange={(
                                  event,
                                ) =>
                                  setUpdateNote(
                                    event.target
                                      .value,
                                  )
                                }
                              />
                            </label>

                            <button
                              type="submit"
                              disabled={
                                taskSaving
                              }
                            >
                              {taskSaving
                                ? "Saving…"
                                : "Submit update"}
                            </button>
                          </form>
                        )}

                        <p className="task-audit-note">
                          Updates are recorded
                          under your signed-in
                          Admin account.
                        </p>

                        {updatesLoading ? (
                          <p>
                            Loading update
                            history…
                          </p>
                        ) : taskUpdates.length ? (
                          <div className="task-update-list">
                            {taskUpdates.map(
                              (
                                update,
                              ) => (
                                <div
                                  className="task-update-item"
                                  key={
                                    update.id
                                  }
                                >
                                  <div>
                                    <strong>
                                      {
                                        update.progress_percentage
                                      }
                                      %
                                    </strong>
                                    {" · "}
                                    {update.updated_by_name ||
                                      "Admin"}

                                    <small>
                                      {formatTaskDate(
                                        update.created_at,
                                      )}
                                    </small>
                                  </div>
                                  <p>
                                    {
                                      update.note
                                    }
                                  </p>
                                </div>
                              ),
                            )}
                          </div>
                        ) : (
                          <p className="user-form-note">
                            No progress updates
                            submitted yet.
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                </section>
              )}
            </>
          ) : page === "Employees" ? (
            <section className="panel users-panel">
              <div className="panel-title">
                <h2>
                  Employees{" "}
                  <span>
                    ({users.length})
                  </span>
                </h2>

                <div className="users-actions">
                  <button
                    type="button"
                    className="secondary"
                    disabled={
                      usersLoading ||
                      saving ||
                      updatingUserId !==
                        null
                    }
                    onClick={() =>
                      void loadUsers()
                    }
                  >
                    <RefreshCw
                      size={15}
                    />
                    Refresh
                  </button>

                  <button
                    type="button"
                    disabled={
                      saving ||
                      updatingUserId !==
                        null
                    }
                    onClick={() => {
                      setShowForm(
                        (previous) =>
                          !previous,
                      );
                      setUsersError("");
                    }}
                  >
                    <Plus size={16} />
                    {showForm
                      ? "Close form"
                      : "Create employee"}
                  </button>
                </div>
              </div>

              {notice && (
                <p className="users-notice">
                  {notice}
                </p>
              )}

              {usersError && (
                <p className="users-error">
                  {usersError}
                </p>
              )}

              {showForm && (
                <form
                  className="user-form"
                  onSubmit={(event) =>
                    void createUser(event)
                  }
                >
                  <h3>
                    Create employee login
                  </h3>

                  <p className="user-form-note">
                    Passwords are handled
                    by Clerk and are not
                    stored in PostgreSQL.
                  </p>

                  <div className="user-form-grid">
                    <label>
                      Full name
                      <input
                        value={
                          fullName
                        }
                        required
                        minLength={2}
                        maxLength={255}
                        onChange={(
                          event,
                        ) =>
                          setFullName(
                            event.target
                              .value,
                          )
                        }
                      />
                    </label>

                    <label>
                      Email address
                      <input
                        type="email"
                        required
                        value={
                          email
                        }
                        onChange={(
                          event,
                        ) =>
                          setEmail(
                            event.target
                              .value,
                          )
                        }
                      />
                    </label>

                    <label>
                      Initial password
                      <input
                        type="password"
                        required
                        minLength={12}
                        value={
                          password
                        }
                        onChange={(
                          event,
                        ) =>
                          setPassword(
                            event.target
                              .value,
                          )
                        }
                      />
                    </label>

                    <label>
                      Application role
                      <select
                        value={role}
                        onChange={(
                          event,
                        ) =>
                          setRole(
                            event.target
                              .value as Role,
                          )
                        }
                      >
                        {ROLES.map(
                          (item) => (
                            <option
                              key={
                                item.value
                              }
                              value={
                                item.value
                              }
                            >
                              {
                                item.label
                              }
                            </option>
                          ),
                        )}
                      </select>
                    </label>
                  </div>

                  <div className="user-form-footer">
                    <button
                      type="button"
                      className="secondary"
                      disabled={
                        saving
                      }
                      onClick={() =>
                        setShowForm(
                          false,
                        )
                      }
                    >
                      Cancel
                    </button>

                    <button
                      type="submit"
                      disabled={
                        saving
                      }
                    >
                      {saving
                        ? "Creating…"
                        : "Create account"}
                    </button>
                  </div>
                </form>
              )}

              {usersLoading ? (
                <div className="users-state">
                  Loading employees…
                </div>
              ) : (
                <div className="user-table-wrap">
                  <table className="user-table">
                    <thead>
                      <tr>
                        <th>
                          Name
                        </th>
                        <th>
                          Email
                        </th>
                        <th>
                          Role
                        </th>
                        <th>
                          Status
                        </th>
                        <th>
                          Action
                        </th>
                      </tr>
                    </thead>

                    <tbody>
                      {users.length ? (
                        users.map(
                          (
                            item,
                          ) => {
                            const protectedUser =
                              item.id ===
                                user.id ||
                              item.role ===
                                "super_admin";

                            const busy =
                              updatingUserId !==
                                null ||
                              saving;

                            return (
                              <tr
                                key={
                                  item.id
                                }
                              >
                                <td>
                                  {
                                    item.full_name
                                  }
                                  {item.id ===
                                    user.id && (
                                    <small>
                                      {" "}
                                      (You)
                                    </small>
                                  )}
                                </td>
                                <td>
                                  {
                                    item.email
                                  }
                                </td>

                                <td>
                                  {item.role ===
                                  "super_admin" ? (
                                    "Super Admin"
                                  ) : (
                                    <select
                                      className="user-role-select"
                                      value={
                                        ROLES.some(
                                          (
                                            role,
                                          ) =>
                                            role.value ===
                                            item.role,
                                        )
                                          ? item.role
                                          : ""
                                      }
                                      disabled={
                                        protectedUser ||
                                        busy
                                      }
                                      onChange={(
                                        event,
                                      ) =>
                                        void updateUser(
                                          item,
                                          "role",
                                          event.target
                                            .value as Role,
                                        )
                                      }
                                    >
                                      {!ROLES.some(
                                        (
                                          role,
                                        ) =>
                                          role.value ===
                                          item.role,
                                      ) && (
                                        <option
                                          value=""
                                          disabled
                                        >
                                          Legacy:
                                          {" "}
                                          {
                                            item.role
                                          }
                                        </option>
                                      )}

                                      {ROLES.map(
                                        (
                                          role,
                                        ) => (
                                          <option
                                            key={
                                              role.value
                                            }
                                            value={
                                              role.value
                                            }
                                          >
                                            {
                                              role.label
                                            }
                                          </option>
                                        ),
                                      )}
                                    </select>
                                  )}
                                </td>

                                <td>
                                  <span
                                    className={`user-status ${
                                      item.is_active
                                        ? "active"
                                        : "inactive"
                                    }`}
                                  >
                                    {item.is_active
                                      ? "Active"
                                      : "Disabled"}
                                  </span>
                                </td>

                                <td>
                                  <button
                                    type="button"
                                    className={`user-status-button ${
                                      item.is_active
                                        ? "deactivate"
                                        : "activate"
                                    }`}
                                    disabled={
                                      protectedUser ||
                                      busy
                                    }
                                    onClick={() =>
                                      void updateUser(
                                        item,
                                        "status",
                                        !item.is_active,
                                      )
                                    }
                                  >
                                    {item.is_active
                                      ? "Deactivate"
                                      : "Activate"}
                                  </button>
                                </td>
                              </tr>
                            );
                          },
                        )
                      ) : (
                        <tr>
                          <td
                            colSpan={5}
                            className="users-state"
                          >
                            No employees
                            found.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : page === "Quotations" &&
            /^\/quotations\/general\/?$/.test(
              window.location.pathname,
            ) ? (
            <GeneralWorkspace
              onBack={() => navigate("/quotations")}
              onBackHandlerChange={setModuleBackHandler}
              isAdmin={
                user.role === "admin" ||
                user.role === "super_admin"
              }
            />
          ) : page === "Quotations" &&
            /^\/quotations\/lighting(?:\/new)?\/?$/.test(
              window.location.pathname,
            ) ? (
            <LightingWorkspace
              mode={
                window.location.pathname.replace(
                  /\/$/,
                  "",
                ) ===
                "/quotations/lighting/new"
                  ? "create"
                  : "list"
              }
              onNavigate={navigate}
              onBackHandlerChange={setModuleBackHandler}
            />
          ) : page === "Quotations" &&
            /^\/quotations\/invoice(?:\/.*)?\/?$/.test(
              window.location.pathname,
            ) ? (
            <InvoiceWorkspace
              onBack={() => navigate("/quotations")}
              onBackHandlerChange={setModuleBackHandler}
            />
          ) : page === "Quotations" ? (
            <InquiryWorkspace
              role="admin"
              view={quotationView}
              selectedId={
                quotationId
              }
              initialProjectId={
                quotationView ===
                "create"
                  ? quotationCreateProjectId
                  : null
              }
              initialProjectName={
                projects.find(
                  (project) =>
                    project.id ===
                    quotationCreateProjectId,
                )?.name || ""
              }
              onViewChange={
                handleQuotationView
              }
              onListChange={
                handleQuotationList
              }
              onSelectLighting={() =>
                navigate(
                  "/quotations/lighting",
                )
              
              }
              onSelectGeneral={() =>
               navigate("/quotations/general")
              }
              onSelectInvoice={() =>
                navigate("/quotations/invoice")
              }
              onSelectPingoScreens={() => {
                navigate("/pingo-screens");
              }}
              onSelectPurchaseOrder={() => navigate("/purchase-orders")}
            />
          ) : page === "Attendance" ? (
            <section className="panel">
              <div className="panel-title">
                <h2>
                  Monthly attendance
                </h2>
                <span>
                  Coming soon
                </span>
              </div>

              <div className="empty">
                <CalendarCheck
                  size={30}
                />
                <strong>
                  Attendance module is
                  not active yet
                </strong>
                <p>
                  Monthly attendance
                  upload, validation,
                  and employee records
                  will be available
                  when we build this
                  module.
                </p>
              </div>
            </section>
          ) : (
            <section className="panel">
              <div className="panel-title">
                <h2>
                  {page}
                </h2>
                <span>
                  Planned
                </span>
              </div>

              <div className="empty">
                <FileText
                  size={30}
                />
                <strong>
                  {page} is not
                  connected yet
                </strong>
              </div>
            </section>
          )}
        </main>
      </section>
    </div>
  );
}
