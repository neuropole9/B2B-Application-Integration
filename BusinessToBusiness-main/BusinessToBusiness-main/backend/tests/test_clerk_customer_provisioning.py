from types import SimpleNamespace

from app import clerk_auth
from app.models import User


class FakeUsers:
    def __init__(self, matches=None):
        self.matches = matches or []
        self.created = []
        self.updated = []

    def list(self, *, request):
        assert request == {"email_address": ["customer@example.com"]}
        return self.matches

    def create(self, **values):
        self.created.append(values)
        return SimpleNamespace(id="clerk-new")

    def update(self, **values):
        self.updated.append(values)
        return SimpleNamespace(id=values["user_id"])


def account():
    return User(
        id="local-user",
        name="Portal Customer",
        email="customer@example.com",
        role="USER",
        status="PENDING",
        password_hash="placeholder",
        workspaces=["AUTOMATION"],
    )


def test_provision_creates_missing_clerk_identity(monkeypatch):
    users = FakeUsers()
    monkeypatch.setattr(clerk_auth.settings, "clerk_auth_enabled", True)
    monkeypatch.setattr(clerk_auth, "clerk_client", lambda: SimpleNamespace(users=users))

    result = clerk_auth.provision_clerk_user(account(), "CustomerPassword@123")

    assert result == "clerk-new"
    assert users.created[0]["external_id"] == "local-user"
    assert users.created[0]["email_address"] == ["customer@example.com"]
    assert users.created[0]["password"] == "CustomerPassword@123"


def test_provision_links_existing_email_and_sets_chosen_password(monkeypatch):
    users = FakeUsers([SimpleNamespace(id="clerk-existing", external_id=None)])
    monkeypatch.setattr(clerk_auth.settings, "clerk_auth_enabled", True)
    monkeypatch.setattr(clerk_auth, "clerk_client", lambda: SimpleNamespace(users=users))

    result = clerk_auth.provision_clerk_user(account(), "CustomerPassword@123")

    assert result == "clerk-existing"
    assert users.updated == [{
        "user_id": "clerk-existing",
        "external_id": "local-user",
        "password": "CustomerPassword@123",
    }]
