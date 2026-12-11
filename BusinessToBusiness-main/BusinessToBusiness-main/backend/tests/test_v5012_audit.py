"""Verified v5.0.12 gaps: absent-header application checks and scoped summaries."""
from sqlalchemy import select
from app import models as m
from app.db import SessionLocal
from tests.test_deployment_rbac import owners, csrf
from tests.test_customer_access import access, assign, activate
from datetime import date
from app.config import settings


def test_admin_without_header_cannot_open_automation_project(owners):
    (_, owner, _), ids, suffix = owners
    with SessionLocal() as db:
        project = db.get(m.Project, ids['project'])
        project.owner.workspaces = ['LIGHTING']
        project.workspace_scope = ['AUTOMATION']
        db.commit()
    assert owner.get(f"/api/v1/projects/{ids['project']}").status_code == 403
    assert ids['project'] not in {row['id'] for row in owner.get('/api/v1/projects').json()}


def test_admin_cannot_create_automation_specification_without_header(owners):
    (_, owner, _), _, suffix = owners
    with SessionLocal() as db:
        actor = db.scalar(select(m.User).where(m.User.email == f'rbac-{suffix}-1@example.com'))
        actor.workspaces = ['LIGHTING']
        category = m.Category(name='Automation scope ' + suffix, workspace='AUTOMATION')
        db.add(category); db.commit(); cid = category.id
    response = owner.post('/api/v1/specification-definitions', headers=csrf(owner), json={
        'workspace':'AUTOMATION', 'category_id':cid, 'spec_key':'voltage', 'label':'Voltage', 'data_type':'number'})
    assert response.status_code == 403, response.text


def test_admin_dashboard_does_not_return_other_customer(owners):
    (_, owner, stranger), _, suffix = owners
    with SessionLocal() as db:
        actor = db.scalar(select(m.User).where(m.User.email == f'rbac-{suffix}-2@example.com'))
        customer = m.Customer(company_name='Private standalone ' + suffix, created_by_id=actor.id)
        db.add(customer); db.commit(); cid = customer.id
    result = owner.get('/api/v1/dashboard?workspace=LIGHTING')
    assert result.status_code == 200
    assert cid not in {row['id'] for row in result.json()['recent_customers']}
    assert cid not in {row['id'] for row in owner.get('/api/v1/search',params={'q':'Private standalone '+suffix}).json()}
    assert cid not in {row['id'] for row in owner.get('/api/v1/customers',params={'q':'Private standalone '+suffix}).json()}


def test_customer_query_does_not_match_another_admin_project(owners):
    (_, owner, _), ids, suffix = owners
    with SessionLocal() as db:
        foreign=db.get(m.Project,ids['other_project']);foreign.name='ForeignSecret-'+suffix;db.commit()
    assert owner.get('/api/v1/customers',params={'q':'ForeignSecret-'+suffix}).json() == []


def test_customer_summary_respects_building_and_commercial_scope(access):
    result = assign(access, building_id=access['buildings'][0], permissions=['rooms.manage','reports.view'])
    client = activate(access, result)
    with SessionLocal() as db:
        project = db.get(m.Project, access['projects'][0])
        cid = project.customer_id
        inquiry = m.Inquiry(number='CUST-I-' + access['suffix'], project_id=project.id,
            customer_id=cid, owner_id=project.owner_id, building_id=access['buildings'][1], workspace='LIGHTING')
        db.add(inquiry); db.flush()
        quote = m.Quotation(number='CUST-Q-' + access['suffix'], project_id=project.id,
            customer_id=cid, inquiry_id=inquiry.id, building_id=access['buildings'][1], workspace='LIGHTING', grand_total=9999)
        db.add(quote); db.commit(); qid=quote.id
    response = client.get(f'/api/v1/customers/{cid}')
    assert response.status_code == 200, response.text
    data=response.json()
    assert data['summary']['buildings'] == 1
    assert qid not in {row['id'] for row in data['quotations']}
    assert not data['summary'].get('outstanding')
    client.close()


def test_sales_target_and_drilldown_do_not_cross_admins(owners):
    (_, owner, stranger), ids, suffix = owners
    with SessionLocal() as db:
        project = db.get(m.Project, ids['project'])
        target = m.SalesTarget(name='Private target ' + suffix, target_type='ORDERS',
            period_type='MONTHLY', period_start=date.today(), period_end=date.today(),
            target_amount=100, assigned_by=project.owner_id)
        db.add(target); db.commit(); tid=target.id
    assert tid not in {x['id'] for x in stranger.get('/api/v1/sales-targets').json()}
    assert stranger.get(f'/api/v1/sales-targets/id/{tid}').status_code == 403
    assert 'Private target ' + suffix not in stranger.get('/api/v1/sales-targets/export.csv').text
    assert owner.get(f'/api/v1/sales-targets/id/{tid}').status_code == 200


def test_email_delivery_list_and_retry_do_not_cross_admins(owners):
    (_, owner, stranger), ids, suffix = owners
    with SessionLocal() as db:
        project = db.get(m.Project, ids['project'])
        row = m.EmailDelivery(template_key='audit', recipient='private@example.com', subject='Private',
            text_body='Private', html_body='<p>Private</p>', idempotency_key='audit-' + suffix,
            related_type='project', related_id=project.id)
        db.add(row); db.flush()
        db.add(m.AuditLog(actor_id=project.owner_id, action='email.delivery_attempted', entity_type='email_delivery', entity_id=row.id))
        db.commit(); eid=row.id
    assert eid not in {x['id'] for x in stranger.get('/api/v1/email-deliveries').json()}
    assert stranger.post(f'/api/v1/email-deliveries/{eid}/retry', headers=csrf(stranger)).status_code == 403
    assert eid in {x['id'] for x in owner.get('/api/v1/email-deliveries').json()}


def test_admin_cannot_grant_unassigned_application(owners):
    (_, owner, _), ids, suffix = owners
    with SessionLocal() as db:
        p=db.get(m.Project, ids['project']); p.owner.workspaces=['LIGHTING']; p.workspace_scope=['LIGHTING','AUTOMATION']; db.commit()
    response=owner.post('/api/v1/users/invite', headers=csrf(owner), json={
        'name':'Restricted invite', 'email':f'scope-{suffix}@example.com', 'role':'USER', 'workspaces':['AUTOMATION']})
    assert response.status_code == 403
    response=owner.post(f"/api/v1/projects/{ids['project']}/users", headers=csrf(owner), json={
        'name':'Restricted project invite', 'email':f'pscope-{suffix}@example.com',
        'application_access':['AUTOMATION'], 'send_invitation':False})
    assert response.status_code == 403


def test_production_temporary_password_rejected_before_account_creation(access, monkeypatch):
    monkeypatch.setattr(settings, 'environment', 'production')
    monkeypatch.setattr(settings, 'public_app_url', 'https://example.com')
    email=f'prod-temp-{access["suffix"]}@example.com'
    response=access['admin'].post(f"/api/v1/projects/{access['projects'][0]}/users", headers=csrf(access['admin']), json={
        'name':'Production invite', 'email':email, 'onboarding_method':'TEMPORARY_PASSWORD'})
    assert response.status_code == 422
    with SessionLocal() as db:
        assert db.scalar(select(m.User.id).where(m.User.email==email)) is None


def test_serial_list_hides_foreign_project_customer(access):
    from tests.test_customer_access import csrf
    with SessionLocal() as db:
        project=db.get(m.Project,access['projects'][0])
        other=m.User(name='Other serial owner',email=f'serial-{access["suffix"]}@example.com',
            password_hash=project.owner.password_hash,role='ADMIN',workspaces=['LIGHTING'])
        db.add(other);db.flush()
        foreign=m.Project(name='Foreign serial project',customer_id=project.customer_id,owner_id=other.id,workspace_scope=['LIGHTING'])
        db.add(foreign);db.flush()
        serial=m.SerialUnit(serial_number='FOREIGN-'+access['suffix'],product_id=access['products'][0],project_id=foreign.id,customer_id=project.customer_id)
        db.add(serial);db.commit();number=serial.serial_number
    assert number not in {x['serial_number'] for x in access['admin'].get('/api/v1/serial-units').json()}


def test_quotation_pdf_attributes_project_owner_not_downloader(owners):
    from io import BytesIO
    from pypdf import PdfReader
    (super_admin, owner, _), ids, _ = owners
    payload=super_admin.get(f"/api/v1/quotations/{ids['quote']}/pdf")
    assert payload.status_code == 200
    text='\n'.join(page.extract_text() for page in PdfReader(BytesIO(payload.content)).pages)
    assert 'Prepared By:' in text and 'ADMIN1' in text
    assert 'SUPER_ADMIN0' not in text


def test_project_resend_revokes_previous_account_setup_link(owners):
    from urllib.parse import parse_qs, urlparse
    from fastapi.testclient import TestClient
    from app.main import app
    (_, owner, _), ids, suffix = owners
    email=f'mixed-{suffix}@example.com'
    response=owner.post('/api/v1/users/invite',headers=csrf(owner),json={
        'name':'Mixed onboarding','email':email,'role':'USER','workspaces':['LIGHTING']})
    assert response.status_code == 200
    first=response.json();uid=first['user']['id']
    linked=owner.post(f"/api/v1/projects/{ids['project']}/users",headers=csrf(owner),json={
        'name':'Mixed onboarding','email':email,'confirm_existing_user':True,'send_invitation':False})
    assert linked.status_code == 200
    resent=owner.post(f"/api/v1/projects/{ids['project']}/users/{uid}/resend",headers=csrf(owner))
    assert resent.status_code == 200
    with TestClient(app) as anonymous:
        token=parse_qs(urlparse(first['activation_link']).query)['token'][0]
        assert anonymous.post('/api/v1/auth/activate-invitation',json={'token':token,'password':'MixedSecure@123'}).status_code == 409


def test_resend_keeps_membership_application_scope(access):
    result=assign(access,application_access=['LIGHTING'])
    with SessionLocal() as db:
        user=db.get(m.User,result['user_id']);user.workspaces=['LIGHTING','AUTOMATION'];db.commit()
    response=access['admin'].post(f"/api/v1/projects/{access['projects'][0]}/users/{result['user_id']}/resend",headers=csrf(access['admin']))
    assert response.status_code == 200
    with SessionLocal() as db:
        invite=db.get(m.CustomerInvitation,response.json()['id'])
        assert invite.workspace_scope == ['LIGHTING']


def test_account_resend_revokes_previous_project_setup_link(access):
    from urllib.parse import parse_qs,urlparse
    from fastapi.testclient import TestClient
    from app.main import app
    result=assign(access)
    uid=result['user_id']
    response=access['admin'].post(f'/api/v1/users/{uid}/invite/resend',headers=csrf(access['admin']))
    assert response.status_code == 200
    token=parse_qs(urlparse(result['activation_link']).query)['token'][0]
    with TestClient(app) as client:
        assert client.post('/api/v1/auth/activate-invitation',json={'token':token,'password':'Superseded@123'}).status_code == 409


def test_all_authenticated_api_routes_reject_anonymous_requests():
    from fastapi.testclient import TestClient
    from fastapi.routing import APIRoute
    from app.main import app
    import re
    def requires_auth(dependency):
        return getattr(dependency.call,'__name__','') == 'get_current_user' or any(requires_auth(d) for d in dependency.dependencies)
    checked=0
    with TestClient(app) as client:
        client.cookies.set('csrf_token','synthetic-route-audit')
        for route in app.routes:
            if not isinstance(route,APIRoute) or not route.path.startswith('/api/v1/') or not requires_auth(route.dependant):continue
            path=re.sub(r'\{[^}]+\}','00000000-0000-4000-8000-000000000000',route.path)
            for method in route.methods:
                response=client.request(method,path,json={},headers={'X-CSRF-Token':'synthetic-route-audit'})
                assert response.status_code == 401,(method,route.path,response.text)
                checked+=1
    assert checked >= 201
