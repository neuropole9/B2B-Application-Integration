
import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { useAuth } from "../b2bSession";
import {
  Bell,
  Check,
  CheckCheck,
  RefreshCw,
  X,
} from "lucide-react";

import "./notification-bell.css";

const API_URL = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8002"
).replace(/\/$/, "");

type Notification = {
  id: number;
  event_key: string;
  kind: string;
  title: string;
  message: string;
  project_id: number | null;
  task_id: number | null;
  is_read: boolean;
  created_at: string;
};

type NotificationResponse = {
  notifications: Notification[];
  unread_count: number;
};

type Props = {
  onOpenTask?: (
    projectId: number | null,
    taskId: number | null
  ) => void;

  onOpenChat?: (conversationId: number) => void;
};

function getChatConversationId(
  notification: Notification
): number | null {
  if (notification.kind !== "chat_message") {
    return null;
  }

  const match = notification.event_key?.match(
    /^chat:(\d+):\d+$/
  );

  if (!match) return null;

  const id = Number(match[1]);

  return Number.isSafeInteger(id) && id > 0
    ? id
    : null;
}

export default function NotificationBell({
  onOpenTask,
  onOpenChat,
}: Props) {
  const { getToken } = useAuth();

  const root = useRef<HTMLDivElement>(null);

  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Notification[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const api = useCallback(
    async (path: string, method = "GET") => {
      const token = await getToken();

      if (!token) {
        throw new Error("Please sign in again.");
      }

      const response = await fetch(
        `${API_URL}${path}`,
        {
          method,
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      if (!response.ok) {
        const body = await response
          .json()
          .catch(() => null);

        throw new Error(
          typeof body?.detail === "string"
            ? body.detail
            : `Notifications unavailable (HTTP ${response.status})`
        );
      }

      return response.json();
    },
    [getToken]
  );

  const refresh = useCallback(
    async (showLoading = false) => {
      if (showLoading) setLoading(true);

      try {
        const data = (
          await api("/api/notifications?limit=50")
        ) as NotificationResponse;

        setItems(data.notifications);
        setUnread(data.unread_count);
        setError("");
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not load notifications"
        );
      } finally {
        setLoading(false);
      }
    },
    [api]
  );

  useEffect(() => {
    void refresh(true);

    // Poll while the application is visible.
    const interval = window.setInterval(() => {
      if (!document.hidden) {
        void refresh();
      }
    }, 10_000);

    const onVisibilityChange = () => {
      if (!document.hidden) {
        void refresh();
      }
    };

    document.addEventListener(
      "visibilitychange",
      onVisibilityChange
    );

    return () => {
      window.clearInterval(interval);
      document.removeEventListener(
        "visibilitychange",
        onVisibilityChange
      );
    };
  }, [refresh]);

  useEffect(() => {
    if (!open) return;

    const closeOutside = (event: MouseEvent) => {
      if (
        root.current &&
        !root.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    };

    const closeEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };

    document.addEventListener(
      "mousedown",
      closeOutside
    );

    document.addEventListener(
      "keydown",
      closeEscape
    );

    return () => {
      document.removeEventListener(
        "mousedown",
        closeOutside
      );
      document.removeEventListener(
        "keydown",
        closeEscape
      );
    };
  }, [open]);

  const readOne = async (item: Notification) => {
    if (busy) return;

    setBusy(true);

    try {
      if (!item.is_read) {
        await api(
          `/api/notifications/${item.id}/read`,
          "PATCH"
        );
      }

      setItems((previous) =>
        previous.map((n) =>
          n.id === item.id
            ? { ...n, is_read: true }
            : n
        )
      );

      if (!item.is_read) {
        setUnread((count) =>
          Math.max(0, count - 1)
        );
      }

      setError("");

      // Chat notification navigation takes priority,
      // even when the message belongs to a project.
      if (item.kind === "chat_message") {
        const conversationId =
          getChatConversationId(item);

        if (conversationId !== null) {
          setOpen(false);
          onOpenChat?.(conversationId);
        }

        return;
      }

      if (
        item.project_id != null ||
        item.task_id != null
      ) {
        setOpen(false);

        onOpenTask?.(
          item.project_id,
          item.task_id
        );
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to mark notification as read"
      );
    } finally {
      setBusy(false);
    }
  };

  const readAll = async () => {
    if (busy || unread === 0) return;

    setBusy(true);

    try {
      await api(
        "/api/notifications/read-all",
        "POST"
      );

      setItems((previous) =>
        previous.map((n) => ({
          ...n,
          is_read: true,
        }))
      );

      setUnread(0);
      setError("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to mark all as read"
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="notification-bell-root"
      ref={root}
    >
      <button
        type="button"
        className="notification-bell-trigger"
        aria-label={`Notifications${
          unread ? `, ${unread} unread` : ""
        }`}
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => {
          setOpen((value) => !value);

          if (!open) {
            void refresh();
          }
        }}
      >
        <Bell size={20} aria-hidden="true" />

        {unread > 0 && (
          <span className="notification-bell-count">
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div
          className="notification-bell-panel"
          role="dialog"
          aria-label="Notifications"
        >
          <div className="notification-bell-heading">
            <strong>Notifications</strong>

            <div className="notification-bell-heading-actions">
              <button
                type="button"
                title="Refresh"
                aria-label="Refresh notifications"
                onClick={() => void refresh(true)}
                disabled={busy}
              >
                <RefreshCw size={16} />
              </button>

              <button
                type="button"
                title="Close"
                aria-label="Close notifications"
                onClick={() => setOpen(false)}
              >
                <X size={17} />
              </button>
            </div>
          </div>

          <div className="notification-bell-tools">
            <span>{unread} unread</span>

            <button
              type="button"
              disabled={busy || unread === 0}
              onClick={() => void readAll()}
            >
              <CheckCheck size={15} />
              Mark all read
            </button>
          </div>

          {error && (
            <div
              className="notification-bell-error"
              role="alert"
            >
              {error}
            </div>
          )}

          <div className="notification-bell-items">
            {loading ? (
              <div className="notification-bell-empty">
                Loading notifications…
              </div>
            ) : items.length === 0 ? (
              <div className="notification-bell-empty">
                No notifications yet
              </div>
            ) : (
              items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`notification-bell-item ${
                    item.is_read
                      ? "is-read"
                      : "is-unread"
                  }`}
                  disabled={busy}
                  onClick={() => void readOne(item)}
                  title={
                    item.kind === "chat_message"
                      ? "Open conversation"
                      : item.is_read
                        ? "Open related task"
                        : "Mark read and open related task"
                  }
                >
                  <span
                    className="notification-bell-item-dot"
                    aria-hidden="true"
                  />

                  <span className="notification-bell-item-content">
                    <strong>{item.title}</strong>
                    <span>{item.message}</span>
                    <small>
                      {new Date(
                        item.created_at
                      ).toLocaleString()}
                    </small>
                  </span>

                  {item.is_read && (
                    <Check
                      size={14}
                      className="notification-bell-read-icon"
                      aria-hidden="true"
                    />
                  )}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
