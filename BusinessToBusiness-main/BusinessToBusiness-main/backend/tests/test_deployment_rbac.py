"""HTTP regressions for cross-admin ownership and fixed-email onboarding."""
import secrets
from urllib.parse import parse_qs, urlparse
import pytest
from fastapi.testclient import TestClient
from app import models as m
from app.main import app
from app.db import Base, engine, SessionLocal
from app.config import settings
from app.security import hash_password


def csrf(client):
    return {'X-CSRF-Token': client.cookies.get('csrf_token')}


@pytest.fixture
def owners(monkeypatch):
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, 'smtp_host', None)
    suffix = secrets.token_hex(6)
    with SessionLocal() as db:
        people = [m.User(name=role + str(n), email=f'rbac-{suffix}-{n}@example.com',
                  password_hash=hash_password('OwnerSecure@123'), role=role,
                  workspaces=['LIGHTING', 'AUTOMATION'])
                  for n, role in enumerate(['SUPER_ADMIN', 'ADMIN', 'ADMIN'])]
        customer = m.Customer(company_name='RBAC regression ' + suffix)
        db.add_all([*people, customer]); db.flush()
        projects = [m.Project(name='RBAC ' + suffix + str(n), customer_id=customer.id,
                    owner_id=people[n].id, workspace_scope=['LIGHTING']) for n in [1, 2]]
        db.add_all(projects); db.flush()
        building = m.Building(project_id=projects[0].id, name='Owned building')
        inquiry = m.Inquiry(number='R-I-' + suffix, project_id=projects[0].id,
                    customer_id=customer.id, owner_id=people[1].id, workspace='LIGHTING')
        db.add_all([building, inquiry]); db.flush()
        quote = m.Quotation(number='R-Q-' + suffix, inquiry_id=inquiry.id, customer_id=customer.id,
                    project_id=projects[0].id, workspace='LIGHTING')
        db.add(quote); db.flush()
        order = m.Order(number='R-O-' + suffix, quotation_id=quote.id, customer_id=customer.id,
                    project_id=projects[0].id, workspace='LIGHTING')
        db.add(order); db.flush()
        invoice = m.Invoice(number='R-V-' + suffix, order_id=order.id, customer_id=customer.id,
                    project_id=projects[0].id, workspace='LIGHTING')
        db.add(invoice); db.commit()
        ids = dict(project=projects[0].id, other_project=projects[1].id,
                   building=building.id, inquiry=inquiry.id, quote=quote.id, order=order.id, invoice=invoice.id)
        emails = [person.email for person in people]
    clients = [TestClient(app) for _ in emails]
    for client, email in zip(clients, emails):
        assert client.post('/api/v1/auth/login', json={'email': email, 'password': 'OwnerSecure@123'}).status_code == 200
    yield clients, ids, suffix
    for client in clients: client.close()


def test_admin_lists_and_cross_owner_mutations(owners):
    (super_admin, owner, stranger), ids, _ = owners
    assert {ids['project'], ids['other_project']} <= {x['id'] for x in super_admin.get('/api/v1/projects').json()}
    assert ids['project'] in {x['id'] for x in owner.get('/api/v1/projects').json()}
    assert ids['other_project'] not in {x['id'] for x in owner.get('/api/v1/projects').json()}
    attempts = [
        ('get', f"/projects/{ids['project']}", None),
        ('patch', f"/projects/{ids['project']}", {'name': 'Stolen'}),
        ('patch', f"/inquiries/{ids['inquiry']}", {'notes': 'Stolen'}),
        ('patch', f"/quotations/{ids['quote']}/discount", {'discount_percent': 30}),
        ('patch', f"/quotations/{ids['quote']}/terms", {'notes': 'Stolen'}),
        ('post', f"/quotations/{ids['quote']}/revise", None),
        ('post', f"/orders/{ids['order']}/status", {'status': 'CANCELLED'}),
        ('post', f"/orders/{ids['order']}/invoice", None),
        ('post', f"/invoices/{ids['invoice']}/payments", {'amount': 1, 'method': 'BANK_TRANSFER'}),
    ]
    for method, path, body in attempts:
        kwargs = {'headers': csrf(stranger)}
        if body is not None: kwargs['json'] = body
        response = getattr(stranger, method)('/api/v1' + path, **kwargs)
        assert response.status_code == 403, (path, response.text)
    with SessionLocal() as db:
        assert db.get(m.Quotation, ids['quote']).discount_percent == 0
        assert db.get(m.Inquiry, ids['inquiry']).notes is None


def test_super_admin_can_list_projects_across_active_workspace(owners):
    (super_admin, _, _), ids, _ = owners
    with SessionLocal() as db:
        db.get(m.Project, ids['other_project']).workspace_scope = ['AUTOMATION']
        db.commit()
    lighting = super_admin.get('/api/v1/projects', headers={'X-Application': 'LIGHTING'})
    assert lighting.status_code == 200
    assert ids['other_project'] not in {row['id'] for row in lighting.json()}
    all_projects = super_admin.get('/api/v1/projects?all_workspaces=true', headers={'X-Application': 'LIGHTING'})
    assert all_projects.status_code == 200
    assert {ids['project'], ids['other_project']} <= {row['id'] for row in all_projects.json()}


def test_invitation_activation_ownership_and_disable(owners):
    (super_admin, owner, stranger), ids, suffix = owners
    body = {'name': 'Invitee', 'email': f'invite-{suffix}@example.com', 'role': 'ADMIN', 'workspaces': ['LIGHTING']}
    assert owner.post('/api/v1/users/invite', headers=csrf(owner), json=body).status_code == 403
    assert super_admin.post('/api/v1/users/invite', headers=csrf(super_admin), json=body).status_code == 200
    body.update(role='USER', email=f'user-{suffix}@example.com')
    result = owner.post('/api/v1/users/invite', headers=csrf(owner), json=body)
    assert result.status_code == 200, result.text
    uid = result.json()['user']['id']
    assert uid not in {x['id'] for x in stranger.get('/api/v1/users').json()}
    assert stranger.post(f'/api/v1/users/{uid}/status', headers=csrf(stranger), json={'status':'DISABLED'}).status_code == 403
    raw = parse_qs(urlparse(result.json()['activation_link']).query)['token'][0]
    client = TestClient(app)
    assert client.get('/api/v1/auth/invitation-info', params={'token':raw}).json()['email'] == body['email']
    activated = client.post('/api/v1/auth/activate-invitation', json={
        'token':raw, 'password':'InviteSecure@123', 'name':'Chosen name', 'phone':'1234567890', 'email':'replacement@example.com'})
    assert activated.status_code == 200, activated.text
    assert activated.json()['email'] == body['email']
    assert client.post('/api/v1/auth/login', json={'email':body['email'], 'password':'InviteSecure@123'}).status_code == 200
    with SessionLocal() as db:
        user = db.get(m.User, uid)
        assert user.name == 'Chosen name' and user.phone == '1234567890'
        assert user.created_by_id is not None
    assert owner.post(f'/api/v1/users/{uid}/status', headers=csrf(owner), json={'status':'DISABLED'}).status_code == 200
    assert client.get('/api/v1/auth/me').status_code == 401
    assert client.post('/api/v1/auth/refresh', headers=csrf(client)).status_code in {401, 403}
    assert client.post('/api/v1/auth/login', json={'email':body['email'], 'password':'InviteSecure@123'}).status_code in {401, 403}
    client.close()


def test_production_invitation_never_returns_token(owners, monkeypatch):
    (_, owner, _), _, suffix = owners
    monkeypatch.setattr(settings, 'environment', 'production')
    monkeypatch.setattr(settings, 'public_app_url', 'https://example.com')
    response = owner.post('/api/v1/users/invite', headers=csrf(owner), json={
        'name':'Production invite', 'email':f'prod-{suffix}@example.com', 'role':'USER', 'workspaces':['LIGHTING']})
    assert response.status_code == 200, response.text
    assert response.json()['activation_link'] is None
    uid = response.json()['user']['id']
    resent = owner.post(f'/api/v1/users/{uid}/invite/resend', headers=csrf(owner))
    assert resent.status_code == 200 and resent.json()['activation_link'] is None


def test_admin_workspace_scope_customer_ownership_and_owner_transfer(owners):
    (super_admin, owner, stranger), ids, suffix = owners
    # Admin application access is a server-side boundary, not only a UI filter.
    with SessionLocal() as db:
        owner_user = db.scalar(__import__('sqlalchemy').select(m.User).where(m.User.email.like(f'rbac-{suffix}-1@%')))
        owner_user.workspaces = ['LIGHTING']
        db.commit()
    assert owner.get('/api/v1/projects', headers={'X-Application':'AUTOMATION'}).status_code == 403

    # A customer created by an admin is immediately visible/manageable even before
    # a project exists, while another admin cannot read or attach it.
    created = owner.post('/api/v1/customers', headers=csrf(owner), json={'company_name':'Standalone ' + suffix})
    assert created.status_code == 200, created.text
    cid = created.json()['id']
    assert cid in {x['id'] for x in owner.get('/api/v1/customers').json()}
    assert stranger.get(f'/api/v1/customers/{cid}').status_code == 403
    attempt = stranger.post(f'/api/v1/customers/{cid}/projects', headers=csrf(stranger), json={
        'name':'Cross owner', 'workspace_scope':['LIGHTING']})
    assert attempt.status_code == 403

    # Project ownership transfer is a SUPER_ADMIN action and target must be an
    # active administrator.
    with SessionLocal() as db:
        owner_user = db.get(m.Project, ids['project']).owner
        stranger_user = db.get(m.Project, ids['other_project']).owner
        stranger_id = stranger_user.id
    denied = owner.patch(f"/api/v1/projects/{ids['project']}", headers=csrf(owner), json={'owner_id':stranger_id})
    assert denied.status_code == 403
    moved = super_admin.patch(f"/api/v1/projects/{ids['project']}", headers=csrf(super_admin), json={'owner_id':stranger_id})
    assert moved.status_code == 200, moved.text
    assert owner.get(f"/api/v1/projects/{ids['project']}").status_code == 403
    assert stranger.get(f"/api/v1/projects/{ids['project']}").status_code == 200


def test_pending_account_disable_reenable_can_resend(owners):
    (_, owner, _), _, suffix = owners
    result = owner.post('/api/v1/users/invite', headers=csrf(owner), json={
        'name':'Pending User', 'email':f'pending-{suffix}@example.com', 'role':'USER', 'workspaces':['LIGHTING']})
    assert result.status_code == 200, result.text
    uid = result.json()['user']['id']
    disabled = owner.post(f'/api/v1/users/{uid}/status', headers=csrf(owner), json={'status':'DISABLED'})
    assert disabled.status_code == 200 and disabled.json()['status'] == 'DISABLED'
    enabled = owner.post(f'/api/v1/users/{uid}/status', headers=csrf(owner), json={'status':'ACTIVE'})
    assert enabled.status_code == 200 and enabled.json()['status'] == 'PENDING'
    resent = owner.post(f'/api/v1/users/{uid}/invite/resend', headers=csrf(owner))
    assert resent.status_code == 200, resent.text


def test_disabled_managed_account_can_be_permanently_deleted(owners):
    (_, owner, stranger), _, suffix = owners
    result = owner.post('/api/v1/users/invite', headers=csrf(owner), json={
        'name': 'Delete Me', 'email': f'delete-{suffix}@example.com',
        'role': 'USER', 'workspaces': ['LIGHTING'],
    })
    assert result.status_code == 200, result.text
    uid = result.json()['user']['id']

    assert owner.delete(f'/api/v1/users/{uid}', headers=csrf(owner)).status_code == 409
    assert stranger.delete(f'/api/v1/users/{uid}', headers=csrf(stranger)).status_code == 403
    assert owner.post(f'/api/v1/users/{uid}/status', headers=csrf(owner), json={'status': 'DISABLED'}).status_code == 200
    deleted = owner.delete(f'/api/v1/users/{uid}', headers=csrf(owner))
    assert deleted.status_code == 204, deleted.text
    with SessionLocal() as db:
        assert db.get(m.User, uid) is None


def test_user_delete_protects_current_account(owners):
    (super_admin, _, _), _, _ = owners
    current_id = super_admin.get('/api/v1/auth/me').json()['user']['id']
    assert super_admin.delete('/api/v1/users/' + current_id, headers=csrf(super_admin)).status_code == 400


def test_managed_access_can_assign_both_applications_projects_and_permissions(owners):
    (super_admin, owner, _), ids, suffix = owners
    with SessionLocal() as db:
        second = db.get(m.Project, ids['other_project'])
        second.workspace_scope = ['AUTOMATION']
        db.commit()
    invited = super_admin.post('/api/v1/users/invite', headers=csrf(super_admin), json={
        'name': 'Dual Application User', 'email': f'dual-{suffix}@example.com',
        'role': 'USER', 'workspaces': ['LIGHTING'],
    })
    assert invited.status_code == 200, invited.text
    uid = invited.json()['user']['id']
    updated = super_admin.put(f'/api/v1/users/{uid}/access', headers=csrf(super_admin), json={
        'project_ids': [ids['project'], ids['other_project']],
        'workspaces': ['LIGHTING', 'AUTOMATION'],
        'permissions': ['documents.view', 'reports.view', 'rooms.manage'],
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()['workspaces'] == ['AUTOMATION', 'LIGHTING']
    assert set(updated.json()['project_ids']) == {ids['project'], ids['other_project']}
    with SessionLocal() as db:
        memberships = db.scalars(__import__('sqlalchemy').select(m.ProjectUser).where(m.ProjectUser.user_id == uid)).all()
        assert {workspace for membership in memberships for workspace in membership.workspace_scope} == {'LIGHTING', 'AUTOMATION'}
        assert all('rooms.manage' in membership.permissions for membership in memberships)


def test_super_admin_can_edit_admin_applications_and_projects(owners):
    (super_admin, owner, _), ids, _ = owners
    with SessionLocal() as db:
        owner_id = db.get(m.Project, ids['project']).owner_id
        db.get(m.Project, ids['other_project']).workspace_scope = ['AUTOMATION']
        db.commit()
    updated = super_admin.put(f'/api/v1/users/{owner_id}/access', headers={**csrf(super_admin), 'X-Application': 'LIGHTING'}, json={
        'project_ids': [ids['project'], ids['other_project']],
        'workspaces': ['LIGHTING', 'AUTOMATION'],
        'permissions': [],
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()['workspaces'] == ['AUTOMATION', 'LIGHTING']
    with SessionLocal() as db:
        assert db.get(m.Project, ids['other_project']).owner_id == owner_id


def test_super_admin_can_create_admin_with_cross_application_projects(owners, monkeypatch):
    import sys
    from types import SimpleNamespace

    (super_admin, _, _), ids, suffix = owners
    monkeypatch.setitem(sys.modules, 'app.clerk_auth', SimpleNamespace(
        create_clerk_user=lambda account, password: None,
    ))
    with SessionLocal() as db:
        db.get(m.Project, ids['other_project']).workspace_scope = ['AUTOMATION']
        db.commit()
    created = super_admin.post('/api/v1/users', headers={**csrf(super_admin), 'X-Application': 'LIGHTING'}, json={
        'name': 'Cross Application Admin',
        'email': f'cross-admin-{suffix}@example.com',
        'temporary_password': 'Abcd123!',
        'role': 'ADMIN',
        'project_ids': [ids['project'], ids['other_project']],
    })
    assert created.status_code == 200, created.text
    assert created.json()['workspaces'] == ['AUTOMATION', 'LIGHTING']
    with SessionLocal() as db:
        created_id = created.json()['id']
        assert db.get(m.Project, ids['project']).owner_id == created_id
        assert db.get(m.Project, ids['other_project']).owner_id == created_id


def test_deleting_disabled_admin_transfers_owned_projects_and_inquiries(owners):
    (super_admin, owner, _), ids, suffix = owners
    invited = super_admin.post('/api/v1/users/invite', headers=csrf(super_admin), json={
        'name': 'Temporary Administrator', 'email': f'temporary-admin-{suffix}@example.com',
        'role': 'ADMIN', 'workspaces': ['AUTOMATION'],
    })
    assert invited.status_code == 200, invited.text
    uid = invited.json()['user']['id']
    with SessionLocal() as db:
        project = db.get(m.Project, ids['other_project'])
        project.owner_id = uid
        inquiry = db.get(m.Inquiry, ids['inquiry'])
        inquiry.owner_id = uid
        db.commit()
    assert super_admin.post(f'/api/v1/users/{uid}/status', headers=csrf(super_admin), json={'status':'DISABLED'}).status_code == 200
    deleted = super_admin.delete(f'/api/v1/users/{uid}', headers=csrf(super_admin))
    assert deleted.status_code == 204, deleted.text
    super_admin_id = super_admin.get('/api/v1/auth/me').json()['user']['id']
    with SessionLocal() as db:
        assert db.get(m.User, uid) is None
        assert db.get(m.Project, ids['other_project']).owner_id == super_admin_id
        assert db.get(m.Inquiry, ids['inquiry']).owner_id == super_admin_id


def test_eight_character_password_policy_and_clerk_csp():
    from pydantic import ValidationError
    from app.api import ManagedAccountIn
    from app.release_api import PasswordChangeIn
    from app.release5_api import ActivationIn

    valid = 'Abcd123!'
    assert ManagedAccountIn(name='Test', email='eight@example.com', temporary_password=valid).temporary_password == valid
    assert PasswordChangeIn(current_password='old', new_password=valid).new_password == valid
    assert ActivationIn(token='t' * 32, password=valid).password == valid
    with pytest.raises(ValidationError):
        PasswordChangeIn(current_password='old', new_password='Abc12!x')

    with TestClient(app) as client:
        csp = client.get('/health').headers['content-security-policy']
    assert 'https://clerk-telemetry.com' in csp
    assert "style-src 'self' 'unsafe-inline' https://*.clerk.accounts.dev https://*.clerk.com" in csp
