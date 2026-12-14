import { useEffect, useRef, useState } from "react";
import { logout } from "../b2bSession";
import { ChevronDown, LogOut, Mail, UserRound } from "lucide-react";
import "./profile-menu.css";

type ProfileMenuProps = {
  name: string;
  email: string;
};

export default function ProfileMenu({ name, email }: ProfileMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const displayName = name.trim() || "Employee";
  const displayEmail = email.trim() || "";
  const initial = (displayName || displayEmail).charAt(0).toUpperCase();

  useEffect(() => {
    if (!open) return;
    const closeOnOutsideClick = (event: MouseEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  return (
    <div className="alpha-profile" ref={containerRef}>
      <button
        type="button"
        className="alpha-profile-trigger"
        aria-label="Open account menu"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="alpha-profile-avatar alpha-profile-initial">{initial}</span>
        <span className="alpha-profile-trigger-name">{displayName}</span>
        <ChevronDown size={15} className={open ? "alpha-profile-chevron-open" : ""} />
      </button>
      {open && (
        <div className="alpha-profile-popover" role="menu" aria-label="Account">
          <div className="alpha-profile-card">
            <span className="alpha-profile-avatar alpha-profile-avatar-large alpha-profile-initial">{initial}</span>
            <div className="alpha-profile-identity">
              <strong title={displayName}>{displayName}</strong>
              <span title={displayEmail}>{displayEmail}</span>
            </div>
          </div>
          <div className="alpha-profile-meta">
            <UserRound size={16} aria-hidden="true" /><span>{displayName}</span>
          </div>
          <div className="alpha-profile-meta">
            <Mail size={16} aria-hidden="true" /><span>{displayEmail}</span>
          </div>
          <div className="alpha-profile-divider" />
            <button type="button" role="menuitem" className="alpha-profile-signout" onClick={() => void logout()}>
              <LogOut size={17} aria-hidden="true" /> Sign out
            </button>
        </div>
      )}
    </div>
  );
}
