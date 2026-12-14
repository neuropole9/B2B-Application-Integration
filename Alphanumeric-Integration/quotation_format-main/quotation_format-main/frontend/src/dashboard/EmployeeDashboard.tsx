import InquiryWorkspace, { type QuotationView } from "../features/quotations/InquiryWorkspace";
import "../features/quotations/quotation.css";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { useAuth } from "../b2bSession";
import ProfileMenu from "../components/ProfileMenu";
import NotificationBell from "../components/NotificationBell";

import {
  ArrowLeft, CalendarDays, CalendarCheck, CheckCircle2, ClipboardList, FolderKanban, Flag, FileText,
  LayoutDashboard, MapPin, Menu, RefreshCw, Send,
} from "lucide-react";

type User = {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
};
type Project = {
  id: number;
  name: string;
  location: string;
  project_manager_id: number;
  is_project_manager: boolean;
  stage: string;
  completion_percentage: number;
};
type Task = {
  id: number;
  project_id: number;
  project_name: string;
  title: string;
  description: string;
  assigned_to: number;
  priority: string;
  status: string;
  progress_percentage: number;
  due_date: string | null;
  last_progress_at: string | null;
  created_at: string | null;
  completed_at?: string | null;
};
type TaskUpdate = {
  id: number;
  task_id: number;
  updated_by: number;
  progress_percentage: number;
  note: string;
  created_at: string | null;
};

type EmployeePage = "dashboard" | "projects" | "tasks" | "calendar" | "attendance" | "quotations";
const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8002").replace(/\/$/, "");
// The 2-hour red flag counts working time only (Monday–Friday, 9:00–18:00).
// This frontend-only calculation uses the browser's local timezone.
// A new task starts at creation; each saved progress update resets the timer.
const WORK_START_HOUR = 9;
const WORK_END_HOUR = 18;
const WORKING_DAYS = new Set([1, 2, 3, 4, 5]);
const TWO_HOURS_MS = 2 * 60 * 60 * 1000;

const getWorkingTimeMs = (start: Date, end: Date): number => {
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
};

const isTaskOverdue = (
  task: { status: string; created_at: string | null; last_progress_at: string | null },
  now: number,
) => {
  if (task.status === "completed") return false;
  const lastActivity = task.last_progress_at || task.created_at;
  if (!lastActivity) return false;
  const startedAt = new Date(lastActivity);
  if (!Number.isFinite(startedAt.getTime())) return false;
  return getWorkingTimeMs(startedAt, new Date(now)) >= TWO_HOURS_MS;
};

const stageLabel = (value: string) => value.replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
const formatDate = (value: string | null) => value ? new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—";
const pageFromPath = (path: string): EmployeePage => path.startsWith("/my-quotations") ? "quotations" : path === "/my-projects" ? "projects" : path === "/my-tasks" ? "tasks" : path === "/my-calendar" ? "calendar" : path === "/my-attendance" ? "attendance" : "dashboard";
const pagePath: Record<EmployeePage, string> = {
  dashboard: "/",
  projects: "/my-projects",
  tasks: "/my-tasks",
  calendar: "/my-calendar",
  attendance: "/my-attendance",
  quotations: "/my-quotations",
};

export default function EmployeeDashboard({ user }: { user: User }) {
  const { getToken } = useAuth();
  const [flagClock, setFlagClock] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setFlagClock(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);
  const [page, setPage] = useState<EmployeePage>(() => pageFromPath(window.location.pathname));
  const quotationLocation = (path: string): { view: QuotationView; id: string | null } => {
    if (path === "/my-quotations/new") return { view: "create", id: null };
    const match = path.match(/^\/my-quotations\/([^/]+)(?:\/(edit))?$/);
    if (match) return { view: match[2] ? "editor" : "detail", id: decodeURIComponent(match[1]) };
    return { view: "overview", id: null };
  };
  const [quotationView, setQuotationView] = useState<QuotationView>(() => quotationLocation(window.location.pathname).view);
  const [quotationId, setQuotationId] = useState<string | null>(() => quotationLocation(window.location.pathname).id);
  const handleQuotationView = useCallback((next: QuotationView, id?: string | null) => {
    const nextId = id ?? null;
    const path = next === "create" ? "/my-quotations/new" :
      (next === "detail" || next === "editor") && nextId ?
        `/my-quotations/${encodeURIComponent(nextId)}${next === "editor" ? "/edit" : ""}` :
        "/my-quotations";
    if (window.location.pathname !== path) window.history.pushState(null, "", path);
    setPage("quotations");
    setQuotationView(next);
    setQuotationId(nextId);
    setMenuOpen(false);
  }, []);
  const [menuOpen, setMenuOpen] = useState(false);
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);
  const [history, setHistory] = useState<TaskUpdate[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [progress, setProgress] = useState(0);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);

  const authFetch = useCallback(async (path: string, init?: RequestInit): Promise<Response> => {
    const token = await getToken();
    if (!token) throw new Error("Your session is unavailable. Sign in again.");
    const response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        ...init?.headers,
        Authorization: `Bearer ${token}`,
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
      },
    });
    if (response.status === 401) throw new Error("Your session has expired. Please sign in again.");
    if (response.status === 403) throw new Error("Access denied. Your employee account may be inactive or unassigned.");
    return response;
  }, [getToken]);

  const readError = async (response: Response, fallback: string) => {
    try {
      const payload: { detail?: string | { msg?: string }[] } = await response.json();
      if (typeof payload.detail === "string") return payload.detail;
      if (Array.isArray(payload.detail)) return payload.detail.map((item) => item.msg || "Invalid input").join(", ");
    } catch { /* Response may not be JSON. */ }
    return `${fallback} (${response.status}).`;
  };

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [projectResponse, taskResponse] = await Promise.all([
        authFetch("/api/employee/projects"),
        authFetch("/api/employee/tasks"),
      ]);
      if (!projectResponse.ok) throw new Error(await readError(projectResponse, "Could not load your projects"));
      if (!taskResponse.ok) throw new Error(await readError(taskResponse, "Could not load your tasks"));
      const projectData: { projects: Project[] } = await projectResponse.json();
      const taskData: { tasks: Task[] } = await taskResponse.json();
      setProjects(projectData.projects);
      setTasks(taskData.tasks);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load your workspace.");
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  useEffect(() => { void loadWorkspace(); }, [loadWorkspace]);
  useEffect(() => {
    const onPopState = () => {
      setPage(pageFromPath(window.location.pathname));
      const quotation = quotationLocation(window.location.pathname);
      setQuotationView(quotation.view);
      setQuotationId(quotation.id);
      setSelectedProjectId(null);
      setSelectedTaskId(null);
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const navigate = (next: EmployeePage) => {
    if (window.location.pathname !== pagePath[next]) window.history.pushState(null, "", pagePath[next]);
    setPage(next);
    if (next === "quotations") { setQuotationView("overview"); setQuotationId(null); }
    setSelectedProjectId(null);
    setSelectedTaskId(null);
    setMenuOpen(false);
    setNotice("");
    window.scrollTo(0, 0);
  };

  const selectedProject = projects.find((project) => project.id === selectedProjectId);
  const selectedTask = tasks.find((task) => task.id === selectedTaskId);
  const visibleTasks = useMemo(() => selectedProjectId === null ? tasks : tasks.filter((task) => task.project_id === selectedProjectId), [tasks, selectedProjectId]);
  const completed = tasks.filter((task) => task.status === "completed").length;
  const inProgress = tasks.filter((task) => task.status === "in_progress").length;

  // Existing employee responses do not always include completed_at. In those
  // versions, last_progress_at is the timestamp of the final 100% update,
  // not necessarily the time a manager approved the task.
  const completionEvidence = useCallback((task: Task): { date: Date; isOfficial: boolean } | null => {
    if (task.status !== "completed") return null;
    const official = task.completed_at ? new Date(task.completed_at) : null;
    if (official && !Number.isNaN(official.getTime())) return { date: official, isOfficial: true };
    if (task.progress_percentage !== 100 || !task.last_progress_at) return null;
    const progressDate = new Date(task.last_progress_at);
    return Number.isNaN(progressDate.getTime()) ? null : { date: progressDate, isOfficial: false };
  }, []);

  const [calendarMonth, setCalendarMonth] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const [calendarSelected, setCalendarSelected] = useState(() => {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  });
  const dayKey = (date: Date) =>
    `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
  const completedByDay = useMemo(() => {
    const map = new Map<string, { task: Task; isOfficial: boolean }[]>();
    for (const task of tasks) {
      const evidence = completionEvidence(task);
      if (!evidence) continue;
      const key = dayKey(evidence.date);
      const day = map.get(key) ?? [];
      day.push({ task, isOfficial: evidence.isOfficial });
      map.set(key, day);
    }
    return map;
  }, [tasks, completionEvidence]);
  const undatedCompleted = tasks.filter(task => task.status === "completed" && !completionEvidence(task)).length;
  const moveCalendar = (offset: number) => {
    const next = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth() + offset, 1);
    setCalendarMonth(next);
    setCalendarSelected(dayKey(next));
  };
  const calendarStart = (calendarMonth.getDay() + 6) % 7;
  const daysInMonth = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth() + 1, 0).getDate();
  const selectedCompletions = completedByDay.get(calendarSelected) ?? [];


  const openTask = async (task: Task) => {
    if (window.location.pathname !== "/my-tasks") window.history.pushState(null, "", "/my-tasks");
    setPage("tasks");
    setSelectedProjectId(null);
    setSelectedTaskId(task.id);
    setProgress(task.progress_percentage);
    setNote("");
    setNotice("");
    setHistory([]);
    setHistoryLoading(true);
    try {
      const response = await authFetch(`/api/employee/tasks/${task.id}/updates`);
      if (!response.ok) throw new Error(await readError(response, "Could not load task history"));
      const result: { updates: TaskUpdate[] } = await response.json();
      setHistory(result.updates);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Unable to load history.");
    } finally {
      setHistoryLoading(false);
    }
  };

  const submitProgress = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedTask || saving) return;
    const message = note.trim();
    if (!message) { setNotice("Describe the work completed before submitting."); return; }
    setSaving(true);
    setNotice("");
    try {
      const response = await authFetch(`/api/employee/tasks/${selectedTask.id}/updates`, {
        method: "POST",
        body: JSON.stringify({ progress_percentage: progress, note: message }),
      });
      if (!response.ok) throw new Error(await readError(response, "Could not save progress"));
      const result: { task: Task; update: TaskUpdate } = await response.json();
      setTasks((current) => current.map((task) => task.id === result.task.id ? result.task : task));
      setHistory((current) => [result.update, ...current]);
      setNote("");
      setNotice("Progress saved successfully.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save progress.");
    } finally {
      setSaving(false);
    }
  };

  const taskList = (items: Task[]) => items.length ? (
    <div className="emp-list">
      {items.map((task) => (
        <button type="button" className="emp-task-row" key={task.id} onClick={() => void openTask(task)}>
          <div className="emp-task-main"><strong>{task.title}</strong><span>{task.project_name} · {stageLabel(task.priority)} priority</span>{isTaskOverdue(task, flagClock) && <span className="task-overdue-flag" title="No work update for at least two hours"><Flag size={13} aria-hidden="true"/> Update overdue</span>}</div>
          <span className={`emp-status emp-${task.status}`}>{stageLabel(task.status)}</span>
          <div className="emp-task-progress"><div className="emp-track"><span style={{ width: `${task.progress_percentage}%` }}/></div><small>{task.progress_percentage}%</small></div>
          <span className="emp-task-date">{task.due_date ? formatDate(task.due_date) : "No deadline"}</span>
        </button>
      ))}
    </div>
  ) : <div className="emp-empty">No assigned tasks here yet.</div>;

  return <div className="shell emp-shell">
    <aside className={`sidebar ${menuOpen ? "open" : ""}`}>
      <div className="brand"><strong>AlphaNumeric</strong><small>Employee Workspace</small></div>
      <div className="nav-items">
        {([
          ["dashboard", LayoutDashboard, "Dashboard"],
          ["projects", FolderKanban, "My Projects"],
          ["tasks", ClipboardList, "My Tasks"],
          ["calendar", CalendarDays, "Task Calendar"],
          ["quotations", FileText, "Quotations"],
          ["attendance", CalendarCheck, "My Attendance"],
        ] as const).map(([key, Icon, title]) => <button type="button" key={key} className={`nav-item ${page === key ? "active" : ""}`} onClick={() => navigate(key)}><Icon size={18}/>{title}</button>)}
      </div>
    </aside>
    {menuOpen && <button type="button" className="overlay" aria-label="Close menu" onClick={() => setMenuOpen(false)} />}
    <section className="workarea">
      <header className="topbar"><div className="top-left"><button type="button" className="menu-button" aria-label="Open menu" onClick={() => setMenuOpen(true)}><Menu size={22}/></button><span>Employee Workspace</span></div><div className="notification-header-actions"><NotificationBell onOpenTask={(_projectId, taskId) => { const task = tasks.find((item) => item.id === taskId); if (task) { void openTask(task); } else { navigate("tasks"); } }} /><ProfileMenu name={user.full_name} email={user.email} /></div></header>
      <main className="content emp-content">
        <div className="emp-heading"><div><h1>{page === "dashboard" ? "My Workspace" : page === "projects" ? "My Projects" : page === "attendance" ? "My Attendance" : page === "calendar" ? "Task Calendar" : page === "quotations" ? "My Quotations" : "My Tasks"}</h1></div><button type="button" className="secondary emp-refresh" onClick={() => void loadWorkspace()} disabled={loading}><RefreshCw size={16}/> Refresh</button></div>
        {page === "quotations" && <InquiryWorkspace role="user" view={quotationView} selectedId={quotationId} onViewChange={handleQuotationView} onSelectPurchaseOrder={() => window.location.assign("/purchase-orders")} />}
        {error && <div className="emp-alert" role="alert">{error}</div>}
        {loading ? <div className="emp-empty">Loading your workspace…</div> : <>
          {page === "attendance" && <section className="emp-panel"><div className="emp-panel-heading"><div><h2>My Attendance</h2></div></div><div className="emp-empty">Your attendance records will appear here after monthly attendance management is enabled and the Admin imports attendance data. No attendance data is available yet.</div></section>}
          {page === "dashboard" && <>
            <div className="emp-metrics">
              <div><FolderKanban size={19}/><span>My Projects</span><strong>{projects.length}</strong></div>
              <div><ClipboardList size={19}/><span>My Tasks</span><strong>{tasks.length}</strong></div>
              <div><CalendarDays size={19}/><span>In Progress</span><strong>{inProgress}</strong></div>
              <div><CheckCircle2 size={19}/><span>Completed</span><strong>{completed}</strong></div>
            </div>
          </>}
          {page === "calendar" && (
            <section className="emp-panel emp-calendar-panel" aria-label="My task completion calendar">
              <style>{`
                .emp-calendar-panel { overflow: hidden; }
                .emp-calendar-header { display:flex; align-items:center; justify-content:space-between; gap:16px; padding:24px 26px 18px; flex-wrap:wrap; }
                .emp-calendar-heading h2 { margin:0; font-size:19px; letter-spacing:-.35px; color:#213551; }
                .emp-calendar-heading p { margin:6px 0 0; font-size:12px; color:#8290a6; }
                .emp-calendar-controls { display:flex; gap:7px; align-items:center; }
                .emp-calendar-controls button { cursor:pointer; border:1px solid #e3eaf3; background:#fff; border-radius:8px; min-width:33px; height:33px; padding:0 10px; color:#455b7d; font-size:13px; font-weight:600; }
                .emp-calendar-controls button:hover { background:#f1f6ff; border-color:#bed0f0; }
                .emp-calendar-controls strong { min-width:138px; text-align:center; color:#263a5b; font-size:14px; }
                .emp-calendar-layout { display:grid; grid-template-columns:minmax(0, 1fr) 320px; gap:0; border-top:1px solid #edf1f7; }
                .emp-calendar-main { padding:20px 24px 24px; min-width:0; }
                .emp-calendar-week { display:grid; grid-template-columns:repeat(7, minmax(0,1fr)); margin-bottom:8px; }
                .emp-calendar-week span { text-align:center; color:#9aa6b8; font-size:11px; font-weight:700; padding:6px 0; }
                .emp-calendar-grid { display:grid; grid-template-columns:repeat(7, minmax(0,1fr)); grid-auto-rows:58px; gap:5px; }
                .emp-calendar-day { border:1px solid transparent; background:transparent; border-radius:10px; color:#465572; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:5px; cursor:pointer; font-size:13px; transition:background .15s, border-color .15s; }
                .emp-calendar-day:hover { background:#f2f6fc; }
                .emp-calendar-day.is-selected { background:#edf4ff; border-color:#9cb9ed; color:#2557a7; font-weight:700; }
                .emp-calendar-day.is-today:not(.is-selected) .emp-calendar-number { background:#315cbb; color:white; }
                .emp-calendar-number { width:27px; height:27px; border-radius:50%; display:flex; align-items:center; justify-content:center; }
                .emp-calendar-indicators { display:flex; gap:4px; height:5px; align-items:center; }
                .emp-calendar-dot { width:5px; height:5px; border-radius:50%; }
                .emp-calendar-dot.done { background:#1a9b79; }
                .emp-calendar-dot.due { background:#e0a042; }
                .emp-calendar-legend { display:flex; gap:16px; flex-wrap:wrap; padding-top:17px; font-size:11px; color:#7d8ba2; }
                .emp-calendar-legend-item { display:flex; align-items:center; gap:7px; }
                .emp-calendar-detail { background:#fafcff; border-left:1px solid #edf1f7; padding:25px 22px; min-width:0; }
                .emp-calendar-detail-eyebrow { font-size:10px; letter-spacing:1px; font-weight:800; color:#7b8fae; text-transform:uppercase; }
                .emp-calendar-detail h3 { font-size:18px; color:#213551; margin:8px 0 5px; line-height:1.4; }
                .emp-calendar-detail-count { font-size:12px; color:#7a8aa3; margin:0 0 22px; }
                .emp-calendar-group { margin:22px 0 12px; display:flex; align-items:center; gap:8px; color:#30415f; font-size:12px; font-weight:700; }
                .emp-calendar-group .emp-calendar-dot { height:7px; width:7px; }
                .emp-calendar-task { width:100%; text-align:left; border:1px solid #e7edf5; background:#fff; border-radius:10px; padding:13px 14px; display:flex; flex-direction:column; gap:5px; cursor:pointer; margin-bottom:9px; }
                .emp-calendar-task:hover { border-color:#a9bfeb; background:#fbfdff; }
                .emp-calendar-task strong { font-size:13px; color:#293b58; overflow-wrap:anywhere; }
                .emp-calendar-task span { font-size:11px; color:#8a99ad; }
                .emp-calendar-empty { font-size:12px; line-height:1.6; color:#9ba8ba; padding:12px 0; }
                .emp-calendar-note { margin:18px 0 0; font-size:10px; color:#98a5b7; line-height:1.6; }
                @media(max-width:980px) { .emp-calendar-layout { grid-template-columns:1fr; } .emp-calendar-detail { border-left:0; border-top:1px solid #edf1f7; } }
                @media(max-width:540px) { .emp-calendar-header { padding:18px; } .emp-calendar-main { padding:12px; } .emp-calendar-grid { grid-auto-rows:45px; gap:2px; } .emp-calendar-controls { width:100%; justify-content:space-between; } .emp-calendar-day { font-size:12px; } }
              `}</style>
              <div className="emp-calendar-header">
                <div className="emp-calendar-heading"><h2>Task Calendar</h2><p>Your deadlines and completed work, in one view</p></div>
                <div className="emp-calendar-controls">
                  <button type="button" aria-label="Previous month" onClick={() => moveCalendar(-1)}>←</button>
                  <strong>{calendarMonth.toLocaleDateString(undefined, { month: "long", year: "numeric" })}</strong>
                  <button type="button" aria-label="Next month" onClick={() => moveCalendar(1)}>→</button>
                  <button type="button" onClick={() => { const now = new Date(); setCalendarMonth(new Date(now.getFullYear(), now.getMonth(), 1)); setCalendarSelected(dayKey(now)); }}>Today</button>
                </div>
              </div>
              <div className="emp-calendar-layout">
                <div className="emp-calendar-main">
                  <div className="emp-calendar-week">{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(day => <span key={day}>{day}</span>)}</div>
                  <div className="emp-calendar-grid">
                    {Array.from({ length: calendarStart }, (_, index) => <div key={`blank-${index}`} aria-hidden="true" />)}
                    {Array.from({ length: daysInMonth }, (_, index) => {
                      const date = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth(), index + 1);
                      const key = dayKey(date);
                      const count = completedByDay.get(key)?.length ?? 0;
                      const dueCount = tasks.filter(task => task.status !== "completed" && task.due_date && dayKey(new Date(task.due_date)) === key).length;
                      const active = calendarSelected === key;
                      const isToday = dayKey(new Date()) === key;
                      return <button type="button" key={key} className={`emp-calendar-day${active ? " is-selected" : ""}${isToday ? " is-today" : ""}`} onClick={() => setCalendarSelected(key)} aria-pressed={active} aria-label={`${date.toLocaleDateString(undefined, { dateStyle: "full" })}: ${count} completed, ${dueCount} due`}>
                        <span className="emp-calendar-number">{index + 1}</span>
                        <span className="emp-calendar-indicators">{count > 0 && <span className="emp-calendar-dot done" title={`${count} completed`}/>}{dueCount > 0 && <span className="emp-calendar-dot due" title={`${dueCount} due`}/>}</span>
                      </button>;
                    })}
                  </div>
                  <div className="emp-calendar-legend"><span className="emp-calendar-legend-item"><span className="emp-calendar-dot done"/>Completed</span><span className="emp-calendar-legend-item"><span className="emp-calendar-dot due"/>Upcoming / due</span></div>
                </div>
                <aside className="emp-calendar-detail" aria-label="Tasks on selected date">
                  <div className="emp-calendar-detail-eyebrow">SELECTED DATE</div>
                  <h3>{new Date(`${calendarSelected}T12:00:00`).toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</h3>
                  <p className="emp-calendar-detail-count">{selectedCompletions.length} completed · {tasks.filter(task => task.status !== "completed" && task.due_date && dayKey(new Date(task.due_date)) === calendarSelected).length} due</p>
                  {selectedCompletions.length > 0 && <div className="emp-calendar-group"><span className="emp-calendar-dot done"/>Completed tasks</div>}
                  {selectedCompletions.map(({ task, isOfficial }) => <button type="button" className="emp-calendar-task" key={task.id} onClick={() => void openTask(task)}><strong>{task.title}</strong><span>{task.project_name}</span><span>{isOfficial ? "Completed" : "100% progress recorded"}: {formatDate(isOfficial ? task.completed_at ?? null : task.last_progress_at)}</span></button>)}
                  {tasks.some(task => task.status !== "completed" && task.due_date && dayKey(new Date(task.due_date)) === calendarSelected) && <div className="emp-calendar-group"><span className="emp-calendar-dot due"/>Tasks due</div>}
                  {tasks.filter(task => task.status !== "completed" && task.due_date && dayKey(new Date(task.due_date)) === calendarSelected).map(task => <button type="button" className="emp-calendar-task" key={task.id} onClick={() => void openTask(task)}><strong>{task.title}</strong><span>{task.project_name} · {task.progress_percentage}% complete</span><span>Deadline: {formatDate(task.due_date)}</span></button>)}
                  {selectedCompletions.length === 0 && !tasks.some(task => task.status !== "completed" && task.due_date && dayKey(new Date(task.due_date)) === calendarSelected) && <div className="emp-calendar-empty">No tasks scheduled or completed on this date.</div>}
                  {undatedCompleted > 0 && <p className="emp-calendar-note">{undatedCompleted} completed {undatedCompleted === 1 ? "task has" : "tasks have"} no recorded completion timestamp.</p>}
                  {tasks.some(task => task.status === "completed" && !task.completed_at && task.progress_percentage === 100 && Boolean(task.last_progress_at)) && <p className="emp-calendar-note">Completed dates currently use the final 100% progress update timestamp when an official completion timestamp is unavailable.</p>}
                </aside>
              </div>
            </section>
          )}
          {page === "dashboard" && <>
            <section className="emp-panel"><div className="emp-panel-heading"><div><h2>Assigned Tasks</h2></div><button className="secondary" onClick={() => navigate("tasks")}>View all</button></div>{taskList(tasks.slice(0, 5))}</section>
            <section className="emp-panel"><div className="emp-panel-heading"><div><h2>My Projects</h2></div><button className="secondary" onClick={() => navigate("projects")}>View all</button></div><div className="emp-project-grid">{projects.slice(0, 4).map((project) => <button type="button" className="emp-project-card" key={project.id} onClick={() => { navigate("projects"); setSelectedProjectId(project.id); }}><strong>{project.name}</strong><span><MapPin size={14}/>{project.location}</span><div className="emp-progress-label"><small>{stageLabel(project.stage)}</small><small>{project.completion_percentage}%</small></div><div className="emp-track"><span style={{ width: `${project.completion_percentage}%` }}/></div></button>)}{projects.length === 0 && <div className="emp-empty">No projects have been assigned to you.</div>}</div></section>
          </>}
          {page === "projects" && <>
            {selectedProject ? <>
              <button className="emp-back" onClick={() => setSelectedProjectId(null)}><ArrowLeft size={16}/> All projects</button>
              <section className="emp-panel emp-project-detail"><h2>{selectedProject.name}</h2><p><MapPin size={15}/> {selectedProject.location}</p><div className="emp-project-facts"><div><small>Stage</small><strong>{stageLabel(selectedProject.stage)}</strong></div><div><small>Completion</small><strong>{selectedProject.completion_percentage}%</strong></div><div><small>My role</small><strong>{selectedProject.is_project_manager ? "Project Manager" : "Team Member"}</strong></div></div><div className="emp-track"><span style={{ width: `${selectedProject.completion_percentage}%` }}/></div></section>
              <section className="emp-panel"><div className="emp-panel-heading"><div><h2>My tasks in this project</h2></div></div>{taskList(visibleTasks)}</section>
            </> : <div className="emp-project-grid">{projects.map((project) => <button type="button" key={project.id} className="emp-project-card" onClick={() => setSelectedProjectId(project.id)}><strong>{project.name}</strong><span><MapPin size={14}/>{project.location}</span><div className="emp-progress-label"><small>{stageLabel(project.stage)}</small><small>{project.completion_percentage}%</small></div><div className="emp-track"><span style={{ width: `${project.completion_percentage}%` }}/></div><small className="emp-card-link">View project</small></button>)}{projects.length === 0 && <div className="emp-empty">No projects assigned yet.</div>}</div>}
          </>}
          {page === "tasks" && (selectedTask ? <>
            <button type="button" className="emp-back" onClick={() => { setSelectedTaskId(null); setNotice(""); }}><ArrowLeft size={16}/> All tasks</button>
            <section className="emp-panel emp-task-detail"><div className="emp-panel-heading"><div><h2>{selectedTask.title}</h2><p>{selectedTask.project_name} · {stageLabel(selectedTask.priority)} priority</p>{isTaskOverdue(selectedTask, flagClock) && <span className="task-overdue-flag" title="No work update for at least two hours"><Flag size={13} aria-hidden="true"/> Update overdue — submit your work progress</span>}</div><span className={`emp-status emp-${selectedTask.status}`}>{stageLabel(selectedTask.status)}</span></div><div className="emp-task-detail-body">{selectedTask.description && <p>{selectedTask.description}</p>}<div className="emp-project-facts"><div><small>Progress</small><strong>{selectedTask.progress_percentage}%</strong></div><div><small>Deadline</small><strong>{formatDate(selectedTask.due_date)}</strong></div><div><small>Last update</small><strong>{formatDate(selectedTask.last_progress_at)}</strong></div></div><div className="emp-track"><span style={{ width: `${selectedTask.progress_percentage}%` }}/></div></div></section>
            <section className="emp-panel"><div className="emp-panel-heading"><div><h2>Update Progress</h2></div></div>{selectedTask.status === "completed" ? <div className="emp-empty">This task is completed. No further updates are needed.</div> : <form className="emp-update-form" onSubmit={(event) => void submitProgress(event)}><label>Completion percentage <strong>{progress}%</strong><input type="range" min={selectedTask.progress_percentage} max={100} value={progress} onChange={(event) => setProgress(Number(event.target.value))}/></label><label>Work update<textarea value={note} onChange={(event) => setNote(event.target.value)} required maxLength={5000} rows={4} placeholder="Describe what you completed…"/></label><button type="submit" disabled={saving}><Send size={16}/>{saving ? "Saving…" : "Submit update"}</button></form>}{notice && <div className="emp-alert" role="status">{notice}</div>}</section>
            <section className="emp-panel"><div className="emp-panel-heading"><div><h2>Update History</h2></div></div>{historyLoading ? <div className="emp-empty">Loading history…</div> : history.length ? <div className="emp-history">{history.map((entry) => <div key={entry.id}><div><strong>{entry.progress_percentage}% complete</strong><small>{formatDate(entry.created_at)}</small></div><p>{entry.note}</p></div>)}</div> : <div className="emp-empty">No progress updates recorded yet.</div>}</section>
          </> : <section className="emp-panel"><div className="emp-panel-heading"><div><h2>Assigned Tasks</h2><p>{tasks.length} task{tasks.length === 1 ? "" : "s"}</p></div></div>{taskList(tasks)}</section>)}
        </>}
      </main>
    </section>
  </div>;
}
