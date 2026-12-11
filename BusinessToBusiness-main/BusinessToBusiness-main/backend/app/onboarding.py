"""Account reuse and private, recoverable customer onboarding for both entry points."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from html import escape
import secrets
import smtplib
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import func, select, delete
from sqlalchemy.exc import IntegrityError

from . import models as m
from .config import settings
from .security import hash_password, normalize_email, token_hash
from .services import audit

PROJECT_PERMISSIONS = {
    "rooms.manage", "room_products.manage", "catalogue.view", "documents.view", "reports.view",
    "commercial.documents.view", "commercial.prices.view", "proposals.decide",
    "requests.create", "quotations.accept", "projects.view_own", "products.view",
}
READ_ONLY_PERMISSIONS = sorted({"documents.view", "reports.view", "projects.view_own", "products.view"})
OWNER_PERMISSIONS = sorted(PROJECT_PERMISSIONS - {"products.view", "projects.view_own"})


def validate_permissions(values):
    if not set(values).issubset(PROJECT_PERMISSIONS):
        raise HTTPException(422, "Only supported project permissions may be assigned")
    return sorted(set(values))


def public_url():
    base = settings.public_app_url.rstrip("/")
    parsed = urlsplit(base)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
        raise HTTPException(503, "PUBLIC_APP_URL must be the trusted frontend URL")
    if settings.environment == "production" and parsed.scheme != "https":
        raise HTTPException(503, "Production PUBLIC_APP_URL must use HTTPS")
    return base


def send_access_email(account, project, applications, *, link=None, temporary_password=None, message=None, pending_onboarding=False, role="PROJECT_USER"):
    """Return SMTP acceptance, never claim inbox delivery or log credentials."""
    if not settings.smtp_host: return False
    base = public_url()
    parts = [f"Hello {account.name},", message or "Your AlphaNumeric project access is ready.",
             f"Project: {project.name}", f"Applications: {', '.join(applications)}",
             f"Role: {role}", f"Username: {account.email}", f"Sign in: {base}/login"]
    if temporary_password:
        parts += [f"Temporary password: {temporary_password}",
                  f"Expires in {settings.temporary_password_expiry_hours} hours.",
                  "Sign in and change this password before opening any project."]
    elif link:
        parts += [f"Choose your password: {link}", f"This single-use link expires in {settings.invitation_expiry_hours} hours."]
    elif pending_onboarding:
        parts += ["Your account setup is still pending. Use the setup link or temporary credentials previously sent.",
                  "If they are unavailable or expired, ask your project administrator to resend account setup."]
    else:
        parts += ["Use your existing email and password. Your password has not changed."]
    mail = EmailMessage()
    mail["Subject"] = "AlphaNumeric project access"
    mail["From"] = settings.smtp_from
    mail["To"] = account.email
    mail.set_content("\n\n".join(parts))
    mail.add_alternative('<html><body style="font-family:Arial,sans-serif;color:#0B2E59"><h1>AlphaNumeric</h1>' +
                         ''.join(f'<p>{escape(part)}</p>' for part in parts) + '</body></html>', subtype="html")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_use_tls: smtp.starttls()
        if settings.smtp_username: smtp.login(settings.smtp_username, settings.smtp_password or "")
        smtp.send_message(mail)
    return True


def invalidate_pending(db, account):
    now = datetime.now(timezone.utc)
    for row in db.scalars(select(m.CustomerInvitation).where(
        m.CustomerInvitation.user_id == account.id, m.CustomerInvitation.status == "PENDING")):
        row.status = "REVOKED"; row.revoked_at = now
    for row in db.scalars(select(m.AccountInvitation).where(
        m.AccountInvitation.user_id == account.id, m.AccountInvitation.status == "PENDING")):
        row.status = "REVOKED"; row.revoked_at = now


def dispatch(db, actor, account, project, applications, *, inquiry_id=None, building_id=None,
             role="PROJECT_USER", method="SETUP_LINK", send=True, message=None, new_account=False, preserve_onboarding=False):
    if method == "TEMPORARY_PASSWORD" and settings.environment == "production":
        raise HTTPException(422, "Production onboarding requires a setup link; passwords must not be emailed")
    account = db.scalar(select(m.User).where(m.User.id == account.id).with_for_update().execution_options(populate_existing=True))
    if account.status == "DISABLED":
        db.commit()  # Preserve the explicit assignment without re-enabling the account.
        return {"warning": "Account is disabled. Access was saved; an admin must explicitly re-enable it before onboarding.",
                "email_dispatch_state": "NOT_SENT", "activation_link": None, "email_delivered": False}
    # Established passwords never rotate merely because another project was assigned.
    pending = account.status == "PENDING" or account.must_change_password
    if method == "TEMPORARY_PASSWORD" and not new_account:
        raise HTTPException(409, "Temporary credentials are only for new accounts or explicit pending-credential reissue")
    base = public_url(); now = datetime.now(timezone.utc); raw = secrets.token_urlsafe(48)
    temp = None; link = None
    if pending and not preserve_onboarding:
        invalidate_pending(db, account)
        db.execute(delete(m.AuthSession).where(m.AuthSession.user_id == account.id))
        account.auth_version += 1
        if method == "TEMPORARY_PASSWORD":
            temp = f"An!9{secrets.token_urlsafe(24)}"
            account.password_hash = hash_password(temp)
            account.status = "ACTIVE"; account.must_change_password = True
            account.temporary_password_expires_at = now + timedelta(hours=settings.temporary_password_expiry_hours)
        else:
            account.password_hash = hash_password(secrets.token_urlsafe(48))
            account.status = "PENDING"; account.must_change_password = False
            account.temporary_password_expires_at = None
            link = f"{base}/activate?token={raw}"
    else:
        method = "EXISTING_ACCOUNT"
    row = m.CustomerInvitation(user_id=account.id, inquiry_id=inquiry_id, project_id=project.id,
        building_id=building_id, normalized_email=normalize_email(account.email), token_hash=token_hash(raw),
        workspace_scope=applications, role=role, message=message, onboarding_method=method,
        expires_at=account.temporary_password_expires_at or now + timedelta(hours=settings.invitation_expiry_hours),
        status="PENDING" if pending and not preserve_onboarding else "ACCEPTED", consumed_at=None if pending and not preserve_onboarding else now,
        created_by=actor.id, email_dispatch_state="NOT_SENT")
    db.add(row); db.flush()
    audit(db, actor.id, "access.onboarding_created", "customer_invitation", row.id, {"method": method})
    # Account, project and membership survive an SMTP failure.
    db.commit()
    accepted = False; warning = None
    if send:
        try:
            accepted = send_access_email(account, project, applications, link=link,
                                         temporary_password=temp, message=message, pending_onboarding=pending and preserve_onboarding, role=role)
            row.email_dispatch_state = "SMTP_ACCEPTED" if accepted else "NOT_CONFIGURED"
        except Exception:
            row.email_dispatch_state = "FAILED"
            warning = "Access saved, but SMTP dispatch failed. Use Resend to retry."
        row.last_sent_at = now
    if not accepted and not warning:
        warning = "Access saved. Email was not sent; configure SMTP and use Resend." if send else "Access saved; email was not requested."
    audit(db, actor.id, "access.email_dispatch", "customer_invitation", row.id, {"state": row.email_dispatch_state})
    db.commit()
    return {"id": row.id, "email_dispatch_state": row.email_dispatch_state, "email_delivered": False,
            "smtp_accepted": accepted, "warning": warning, "activation_link": link if not accepted and settings.environment != "production" else None,
            "expires_at": row.expires_at.isoformat(), "onboarding_method": method}


def assign_access(db, actor, project, values, inquiry_id=None):
    public_url()  # Fail configuration validation before mutating the account.
    if values.get("onboarding_method") == "TEMPORARY_PASSWORD" and settings.environment == "production":
        raise HTTPException(422, "Production onboarding requires a setup link; passwords must not be emailed")
    applications = sorted(set(values.get("application_access") or project.workspace_scope or []))
    if not applications or not set(applications).issubset(set(project.workspace_scope or [])):
        raise HTTPException(422, "Choose valid application access")
    from .deps import ensure_workspace
    for application in applications: ensure_workspace(actor, application)
    role = values.get("customer_role") or values.get("role") or "PROJECT_USER"
    if role not in {"CUSTOMER", "PROJECT_USER", "USER"}: raise HTTPException(422, "Invalid project access role")
    permissions = validate_permissions(values.get("permissions") if values.get("permissions") is not None else READ_ONLY_PERMISSIONS)
    building_id = values.get("building_id")
    if building_id:
        building = db.get(m.Building, building_id)
        if not building or building.project_id != project.id: raise HTTPException(422, "Building is outside this project")
    email = normalize_email(values.get("email") or "")
    if values.get("existing_user_id"):
        account = db.get(m.User, values["existing_user_id"])
        if not account: raise HTTPException(404, "Account not found")
        if email and email != normalize_email(account.email): raise HTTPException(422, "Selected account and email do not match")
    else:
        account = db.scalar(select(m.User).where(func.lower(func.trim(m.User.email)) == email).with_for_update())
    reused = account is not None
    if account and account.role != "USER":
        raise HTTPException(
            409,
            "This email belongs to an administrator, staff, or partner account. "
            "Customer portal access requires a separate customer email.",
        )
    if account and actor.role == "ADMIN" and (account.role != "USER" or account.created_by_id != actor.id):
        raise HTTPException(403, "You can only assign users you created")
    if reused and not values.get("confirm_existing_user"):
        raise HTTPException(409, "An account already uses this email. Review and confirm the existing account before linking it.")
    name = values.get("contact_name") or values.get("name")
    if not account:
        if not email or not name: raise HTTPException(422, "Name and email are required")
        account = m.User(name=name.strip(), email=email, phone=values.get("phone"),
                         password_hash=hash_password(secrets.token_urlsafe(48)), role="USER", status="PENDING", workspaces=applications,
                         created_by_id=actor.id)
        db.add(account)
        try: db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "The account was created concurrently. Check the email and confirm the existing account before retrying.")
    else:
        account.workspaces = sorted(set(account.workspaces or []) | set(applications))
    membership = db.scalar(select(m.ProjectUser).where(m.ProjectUser.project_id == project.id,
                              m.ProjectUser.user_id == account.id).with_for_update())
    if membership:
        if membership.status != "ACTIVE": raise HTTPException(409, "Assignment is suspended. Restore it explicitly in Project Access.")
        if membership.building_id != building_id or (membership.workspace_scope is not None and set(membership.workspace_scope) != set(applications)):
            raise HTTPException(409, "An assignment already exists with a different building/application scope. Edit it explicitly in Project Access.")
    else:
        membership = m.ProjectUser(project_id=project.id, user_id=account.id, building_id=building_id,
            role=role, workspace_scope=applications, permissions=permissions, status="ACTIVE", created_by=actor.id)
        db.add(membership); db.flush()
    audit(db, actor.id, "project.user_assigned", "project", project.id, {"user_id": account.id, "building_id": building_id})
    result = dispatch(db, actor, account, project, applications, inquiry_id=inquiry_id, building_id=membership.building_id,
        role=role, method=values.get("onboarding_method", "SETUP_LINK"), send=values.get("send_invitation", True),
        message=values.get("invitation_message"), new_account=not reused, preserve_onboarding=reused)
    from .api import project_user_out
    return {**project_user_out(membership), **result, "invitation_id": result.get("id"),
            "id": membership.id, "user_reused": reused}
