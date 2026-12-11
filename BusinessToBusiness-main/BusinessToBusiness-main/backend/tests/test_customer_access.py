"""Regression fixtures are synthetic and only used in tests."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
from urllib.parse import parse_qs, urlparse
import secrets
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from PIL import Image
from app import models as m
from app.db import Base, engine, SessionLocal
from app.main import app
from app.config import settings
from app.security import hash_password, verify_password
from app.onboarding import OWNER_PERMISSIONS


def csrf(client): return {"X-CSRF-Token": client.cookies.get("csrf_token")}

def token(result): return parse_qs(urlparse(result["activation_link"]).query)["token"][0]


@pytest.fixture()
def access(monkeypatch):
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(settings, "smtp_host", None)
    suffix=secrets.token_hex(6)
    with SessionLocal() as db:
        actor=m.User(name="Access test admin",email=f"admin-{suffix}@example.com",password_hash=hash_password("AccessAdmin@123"),role="ADMIN",workspaces=["LIGHTING","AUTOMATION"])
        customer=m.Customer(company_name="Access test company")
        db.add_all([actor,customer]);db.flush()
        projects=[];buildings=[];floors=[];rooms=[]
        for project_number in range(2):
            project=m.Project(customer_id=customer.id,owner_id=actor.id,name=f"Access project {suffix} {project_number}",workspace_scope=["LIGHTING"])
            db.add(project);db.flush();projects.append(project.id)
            for number in range(3):
                b=m.Building(project_id=project.id,name=f"Building {number}");db.add(b);db.flush()
                f=m.Floor(building_id=b.id,name="Ground");db.add(f);db.flush()
                r=m.Room(floor_id=f.id,name="Test room");db.add(r);db.flush()
                buildings.append(b.id);floors.append(f.id);rooms.append(r.id)
        category=m.Category(workspace="LIGHTING",name=f"Test lighting {suffix}")
        other_category=m.Category(workspace="AUTOMATION",name=f"Test automation {suffix}")
        db.add_all([category,other_category]);db.flush()
        products=[]
        for index,cat in enumerate([category,category,other_category]):
            product=m.Product(category_id=cat.id,workspace=cat.workspace,sku=f"ACCESS-{suffix}-{index}",name=f"Test product {index}",price=100,cost=25,internal_notes="Private supplier note",on_hand=50)
            db.add(product);db.flush();products.append(product.id)
        db.commit()
        email=actor.email
    admin=TestClient(app);admin.post('/api/v1/auth/login',json={"email":email,"password":"AccessAdmin@123"})
    yield {"admin":admin,"projects":projects,"buildings":buildings,"floors":floors,"rooms":rooms,"products":products,"suffix":suffix}
    admin.close()


def assign(access, **extra):
    admin=access["admin"]
    payload={"name":"Test customer","email":f"customer-{access['suffix']}@example.com","send_invitation":False,**extra}
    response=admin.post(f"/api/v1/projects/{access['projects'][0]}/users",headers=csrf(admin),json=payload)
    assert response.status_code==200,response.text
    return response.json()


def activate(access, result):
    client=TestClient(app)
    response=client.post('/api/v1/auth/activate-invitation',json={"token":token(result),"password":"AccessCustomer@123"})
    assert response.status_code==200,response.text
    response=client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":"AccessCustomer@123"})
    assert response.status_code==200,response.text
    return client


def test_normalized_reuse_preserves_password_and_all_assignments(access):
    result=assign(access,email=f"  Customer-{access['suffix']}@EXAMPLE.COM  ")
    client=activate(access,result);admin=access['admin'];uid=result['user_id']
    second=admin.post(f"/api/v1/projects/{access['projects'][1]}/users",headers=csrf(admin),json={"email":result['user']['email'],"name":"Same person"})
    assert second.status_code==409
    second=admin.post(f"/api/v1/projects/{access['projects'][1]}/users",headers=csrf(admin),json={"email":result['user']['email'].upper(),"name":"Same person","confirm_existing_user":True,"send_invitation":False})
    assert second.status_code==200 and second.json()['user_id']==uid
    assert second.json()['activation_link'] is None
    assert len(client.get('/api/v1/projects?workspace=LIGHTING').json())==2
    assert len(client.get(f"/api/v1/projects/{access['projects'][0]}?workspace=LIGHTING").json()['buildings'])==3
    assert client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":"AccessCustomer@123"}).status_code==200
    with SessionLocal() as db:
        assert verify_password('AccessCustomer@123',db.get(m.User,uid).password_hash)


def test_internal_account_cannot_be_linked_as_customer_portal_user(access):
    with SessionLocal() as db:
        internal = m.User(
            name="Internal super admin",
            email=f"internal-{access['suffix']}@example.com",
            password_hash=hash_password("InternalAdmin@123"),
            role="SUPER_ADMIN",
            status="ACTIVE",
            workspaces=["LIGHTING", "AUTOMATION"],
            permissions=["*"],
        )
        db.add(internal)
        db.commit()
        internal_id, internal_email = internal.id, internal.email

    response = access["admin"].post(
        f"/api/v1/projects/{access['projects'][0]}/users",
        headers=csrf(access["admin"]),
        json={
            "name": "Wrong customer",
            "email": internal_email,
            "existing_user_id": internal_id,
            "confirm_existing_user": True,
            "send_invitation": False,
        },
    )

    assert response.status_code == 409
    assert "separate customer email" in response.json()["detail"]
    with SessionLocal() as db:
        assert db.scalar(select(m.ProjectUser.id).where(
            m.ProjectUser.project_id == access["projects"][0],
            m.ProjectUser.user_id == internal_id,
        )) is None


def test_building_scope_direct_endpoints_and_counts(access):
    result=assign(access,building_id=access['buildings'][0]);client=activate(access,result)
    pid=access['projects'][0];b=access['buildings'][1];f=access['floors'][1]
    assert client.get('/api/v1/projects?workspace=LIGHTING').json()[0]['buildings']==1
    assert len(client.get(f'/api/v1/projects/{pid}').json()['buildings'])==1
    for path in [f'/api/v1/projects/{pid}/buildings/{b}',f'/api/v1/projects/{pid}/buildings/{b}/floors/{f}',f'/api/v1/rooms/{access["rooms"][1]}',f'/api/v1/projects/{pid}/buildings/{b}/book.pdf']:
        assert client.get(path).status_code==403,path
    assert all(row.get('id')!=b for row in client.get('/api/v1/search?q=Building&workspace=LIGHTING').json())
    with SessionLocal() as db:
        document=m.ProjectDocument(project_id=pid,building_id=b,title='Restricted plan',document_type='FLOOR_PLAN',revision='A',storage_key='missing.png',file_name='plan.png',mime_type='image/png',size_bytes=10)
        db.add(document);db.commit();did=document.id
    assert client.get(f'/api/v1/project-documents/{did}/file').status_code==403
    assert all(row['id']!=did for row in client.get(f'/api/v1/projects/{pid}/documents').json())


def test_room_and_product_editor_scope_and_allowlist(access):
    result=assign(access);client=activate(access,result);floor=access['floors'][0]
    response=client.post(f'/api/v1/floors/{floor}/rooms',headers=csrf(client),json={"name":"Customer room"})
    assert response.status_code==200,response.text
    room=response.json()['id']
    assert client.patch(f'/api/v1/rooms/{room}',headers=csrf(client),json={"name":"Customer room renamed","notes":"Placement"}).status_code==200
    for body in [{"project_id":access['projects'][1]},{"created_by":"forged"},{"status":"ACTIVE"}]:
        assert client.patch(f'/api/v1/rooms/{room}',headers=csrf(client),json=body).status_code==422
    item=client.post(f'/api/v1/rooms/{room}/products',headers=csrf(client),json={"product_id":access['products'][0],"quantity":2,"workspace":"LIGHTING"})
    assert item.status_code==200,item.text
    iid=item.json()['id']
    assert 'cost' not in item.json()['product'] and 'internal_notes' not in item.json()['product']
    assert item.json()['product']['price']==100
    response=client.patch(f'/api/v1/rooms/{room}/products/{iid}',headers=csrf(client),json={"quantity":3,"notes":"New placement","product_id":access['products'][1]})
    assert response.status_code==200,response.text
    assert response.json()['quantity']==3 and response.json()['product']['id']==access['products'][1]
    for body in [{"quantity":0},{"price":0},{"approval_status":"APPROVED"},{"building_id":"forged"}]:
        assert client.patch(f'/api/v1/rooms/{room}/products/{iid}',headers=csrf(client),json=body).status_code==422
    assert client.post(f'/api/v1/rooms/{room}/products',headers=csrf(client),json={"product_id":access['products'][2],"quantity":1,"workspace":"LIGHTING"}).status_code in {403,422}
    assert client.post('/api/v1/products',headers=csrf(client),json={"workspace":"LIGHTING","category_id":"forged","sku":"FORGED","name":"Forbidden"}).status_code==403
    assert client.post(f'/api/v1/floors/{access["floors"][3]}/rooms',headers=csrf(client),json={"name":"Forbidden room"}).status_code==403
    assert client.delete(f'/api/v1/rooms/{room}/products/{iid}',headers=csrf(client)).status_code==200
    assert client.get(f'/api/v1/rooms/{room}').json()['products']==[]
    assert client.delete(f'/api/v1/rooms/{room}',headers=csrf(client)).status_code==200


def test_readonly_membership_cannot_use_global_project_grants(access):
    result=assign(access,permissions=['catalogue.view']);client=activate(access,result)
    with SessionLocal() as db:
        u=db.get(m.User,result['user_id']);u.permissions=['rooms.manage','room_products.manage'];db.commit()
    assert client.post(f'/api/v1/floors/{access["floors"][0]}/rooms',headers=csrf(client),json={"name":"Not authorized"}).status_code==403
    assert client.post(f'/api/v1/rooms/{access["rooms"][0]}/products',headers=csrf(client),json={"product_id":access['products'][0],"quantity":1}).status_code==403


def test_default_product_view_membership_sees_full_assigned_workspace_catalogue(access):
    result=assign(access);client=activate(access,result)
    response=client.get('/api/v1/products?workspace=LIGHTING')
    assert response.status_code==200,response.text
    visible_ids={row['id'] for row in response.json()}
    assert set(access['products'][:2]).issubset(visible_ids)
    assert access['products'][2] not in visible_ids
    assert client.get('/api/v1/products?workspace=AUTOMATION').status_code==403


def test_suspend_project_disable_account_and_stale_tokens(access):
    result=assign(access);client=activate(access,result);admin=access['admin'];uid=result['user_id'];p1,p2=access['projects']
    assert admin.post(f'/api/v1/projects/{p2}/users',headers=csrf(admin),json={"existing_user_id":uid,"confirm_existing_user":True,"send_invitation":False}).status_code==200
    assert admin.patch(f'/api/v1/projects/{p1}/users/{uid}',headers=csrf(admin),json={"status":"SUSPENDED"}).status_code==200
    assert client.get(f'/api/v1/projects/{p1}').status_code==403
    assert client.get(f'/api/v1/projects/{p2}').status_code==200
    assert admin.patch(f'/api/v1/projects/{p1}/users/{uid}',headers=csrf(admin),json={"status":"ACTIVE"}).status_code==200
    old_cookies=dict(client.cookies)
    assert admin.post(f'/api/v1/users/{uid}/status',headers=csrf(admin),json={"status":"DISABLED"}).status_code==200
    assert client.get('/api/v1/auth/me').status_code==401
    assert client.post('/api/v1/auth/refresh',headers=csrf(client)).status_code==401
    assert client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":"AccessCustomer@123"}).status_code==401
    assert admin.post(f'/api/v1/users/{uid}/status',headers=csrf(admin),json={"status":"ACTIVE"}).status_code==200
    client.cookies.clear();client.cookies.update(old_cookies)
    assert client.get('/api/v1/auth/me').status_code==401
    assert client.post('/api/v1/auth/refresh',headers=csrf(client)).status_code==401
    assert client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":"AccessCustomer@123"}).status_code==200


def test_old_invitation_cannot_restore_disabled_or_suspended_access(access):
    result=assign(access);admin=access['admin'];uid=result['user_id'];pid=access['projects'][0]
    assert admin.patch(f'/api/v1/projects/{pid}/users/{uid}',headers=csrf(admin),json={"status":"SUSPENDED"}).status_code==200
    assert admin.post('/api/v1/auth/activate-invitation',json={"token":token(result),"password":"AccessCustomer@123"}).status_code==403
    admin.patch(f'/api/v1/projects/{pid}/users/{uid}',headers=csrf(admin),json={"status":"ACTIVE"})
    admin.post(f'/api/v1/users/{uid}/status',headers=csrf(admin),json={"status":"DISABLED"})
    assert admin.post('/api/v1/auth/activate-invitation',json={"token":token(result),"password":"AccessCustomer@123"}).status_code==409
    assert admin.post(f'/api/v1/projects/{pid}/users/{uid}/resend',headers=csrf(admin)).status_code==409


def test_resend_rotates_token_and_activation_is_single_use(access):
    result=assign(access);admin=access['admin'];pid=access['projects'][0]
    resent=admin.post(f'/api/v1/projects/{pid}/users/{result["user_id"]}/resend',headers=csrf(admin))
    assert resent.status_code==200
    assert token(resent.json())!=token(result)
    assert admin.post('/api/v1/auth/activate-invitation',json={"token":token(result),"password":"AccessCustomer@123"}).status_code==409
    activated=admin.post('/api/v1/auth/activate-invitation',json={"token":token(resent.json()),"password":"AccessCustomer@123"})
    assert activated.status_code==200
    assert admin.post('/api/v1/auth/activate-invitation',json={"token":token(resent.json()),"password":"AccessCustomer@123"}).status_code==409


def test_temporary_credentials_expiry_backend_gate_and_rotation(access,monkeypatch):
    captured=[]
    monkeypatch.setattr('app.onboarding.send_access_email',lambda *args,**kw:captured.append(kw['temporary_password']) or True)
    result=assign(access,onboarding_method='TEMPORARY_PASSWORD',send_invitation=True)
    client=TestClient(app);password=captured[-1]
    response=client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":password})
    assert response.status_code==200 and response.json()['user']['must_change_password']
    assert client.get('/api/v1/projects').status_code==403
    assert client.get('/api/v1/auth/me').status_code==200
    admin=access['admin'];pid=access['projects'][0];uid=result['user_id']
    assert admin.post(f'/api/v1/projects/{pid}/users/{uid}/reissue-temporary',headers=csrf(admin)).status_code==200
    assert captured[-1]!=password
    assert client.get('/api/v1/auth/me').status_code==401
    assert client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":password}).status_code==401
    password=captured[-1]
    assert client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":password}).status_code==200
    response=client.post('/api/v1/auth/change-password',headers=csrf(client),json={"current_password":password,"new_password":"PermanentAccess@123"})
    assert response.status_code==200,response.text
    assert client.get('/api/v1/projects').status_code==200
    assert client.post('/api/v1/auth/login',json={"email":result['user']['email'],"password":password}).status_code==401
    with SessionLocal() as db:
        account=db.get(m.User,uid);assert account.temporary_password_expires_at is None
    other=assign(access,email=f'expiry-{access["suffix"]}@example.com',onboarding_method='TEMPORARY_PASSWORD',send_invitation=True)
    with SessionLocal() as db:
        db.get(m.User,other['user_id']).temporary_password_expires_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.commit()
    assert client.post('/api/v1/auth/login',json={"email":other['user']['email'],"password":captured[-1]}).status_code==401


def test_smtp_failure_preserves_project_and_pending_state(access,monkeypatch):
    def fail(*args,**kwargs): raise RuntimeError('Simulated SMTP failure')
    monkeypatch.setattr('app.onboarding.send_access_email',fail)
    result=assign(access,send_invitation=True)
    assert result['email_dispatch_state']=='FAILED' and not result['email_delivered']
    assert result['activation_link'] and result['warning']
    with SessionLocal() as db:
        assert db.get(m.Project,access['projects'][0])
        assert db.get(m.User,result['user_id']).status=='PENDING'


def test_media_routes_local_provider_catalogue_visibility_and_missing(access,monkeypatch):
    result=assign(access);client=activate(access,result);admin=access['admin'];pid=access['products'][0]
    buffer=BytesIO();Image.new('RGB',(16,16),(40,70,90)).save(buffer,format='PNG')
    uploaded=admin.post(f'/api/v1/product-variants/{pid}/images',headers=csrf(admin),files={'file':('test.png',buffer.getvalue(),'image/png')})
    assert uploaded.status_code==200,uploaded.text
    mid=uploaded.json()['id']
    monkeypatch.setattr(settings,'media_storage_provider','google_drive')
    for route in ['file','secure-file']:
        response=client.get(f'/api/v1/product-media/{mid}/{route}')
        assert response.status_code==200 and response.content==buffer.getvalue()
        assert response.headers['cache-control']=='private, no-store'
    with SessionLocal() as db:
        row=db.get(m.ProductMedia,mid);row.storage_key='missing-original.png';db.commit()
    for route in ['file','secure-file']:
        assert client.get(f'/api/v1/product-media/{mid}/{route}').status_code==404
    assert client.get(f'/api/v1/product-media/{mid}/file',headers={'X-Application':'AUTOMATION'}).status_code==403


def test_draft_legacy_edit_sync_and_last_removal_do_not_resurrect(access):
    admin=access['admin'];pid=access['projects'][0];room=access['rooms'][0]
    with SessionLocal() as db:
        project=db.get(m.Project,pid)
        inquiry=m.Inquiry(number=f"TEST-{access['suffix']}",customer_id=project.customer_id,project_id=pid,building_id=access['buildings'][0],workspace='LIGHTING',owner_id=project.owner_id or db.scalar(select(m.User.id).where(m.User.email.like(f"admin-{access['suffix']}%"))),status='DRAFT')
        db.add(inquiry);db.flush()
        rr=m.RoomRequirement(inquiry_id=inquiry.id,room_id=room,product_id=access['products'][0],quantity=2,unit='Nos');db.add(rr);db.commit();rid=rr.id;iid=inquiry.id
    client=activate(access,assign(access))
    response=client.patch(f'/api/v1/rooms/{room}/products/legacy:{rid}',headers=csrf(client),json={'quantity':4})
    assert response.status_code==200,response.text
    with SessionLocal() as db: assert db.get(m.RoomRequirement,rid).quantity==4
    sid=response.json()['id']
    assert client.delete(f'/api/v1/rooms/{room}/products/{sid}',headers=csrf(client)).status_code==200
    assert client.get(f'/api/v1/rooms/{room}').json()['products']==[]
    assert client.get(f'/api/v1/projects/{pid}').json()['stats']['products']==0


def test_submitted_legacy_selection_is_locked(access):
    with SessionLocal() as db:
        pid=access['projects'][0];project=db.get(m.Project,pid)
        inquiry=m.Inquiry(number=f"LOCKED-{access['suffix']}",customer_id=project.customer_id,project_id=pid,workspace='LIGHTING',status='SUBMITTED',owner_id=db.scalar(select(m.User.id).where(m.User.email.like(f"admin-{access['suffix']}%"))))
        db.add(inquiry);db.flush();row=m.RoomRequirement(inquiry_id=inquiry.id,room_id=access['rooms'][0],product_id=access['products'][0],quantity=1,unit='Nos');db.add(row);db.commit();rid=row.id
    client=activate(access,assign(access))
    assert client.patch(f'/api/v1/rooms/{access["rooms"][0]}/products/legacy:{rid}',headers=csrf(client),json={'quantity':3}).status_code==409


def test_membership_applications_are_independent_of_account_capabilities(access):
    admin=access['admin'];pid=access['projects'][0]
    with SessionLocal() as db:
        db.get(m.Project,pid).workspace_scope=['LIGHTING','AUTOMATION'];db.commit()
    result=assign(access,application_access=['LIGHTING']);client=activate(access,result)
    with SessionLocal() as db:
        account=db.get(m.User,result['user_id']);account.workspaces=['LIGHTING','AUTOMATION']
        db.add(m.RoomProduct(project_id=pid,building_id=access['buildings'][0],floor_id=access['floors'][0],room_id=access['rooms'][0],product_id=access['products'][2],quantity=7,unit='Nos',approval_status='ADDED',source='ADMIN'))
        db.commit()
    assert client.get(f'/api/v1/projects/{pid}?workspace=AUTOMATION').status_code==403
    assert client.get(f'/api/v1/projects/{pid}/book.pdf?workspace=AUTOMATION').status_code==403
    data=client.get(f"/api/v1/rooms/{access['rooms'][0]}").json()
    assert not any(x['product']['workspace']=='AUTOMATION' for x in data['products'])
    assert client.post(f"/api/v1/rooms/{access['rooms'][0]}/products",headers=csrf(client),json={'product_id':access['products'][2],'quantity':1}).status_code==403
    updated=admin.patch(f"/api/v1/projects/{pid}/users/{result['user_id']}",headers=csrf(admin),json={'application_access':['LIGHTING','AUTOMATION']})
    assert updated.status_code==200
    assert client.get(f'/api/v1/projects/{pid}?workspace=AUTOMATION').status_code==200


def test_expired_token_and_pending_disable_restore_remain_recoverable(access):
    result=assign(access);admin=access['admin'];uid=result['user_id'];pid=access['projects'][0]
    with SessionLocal() as db:
        row=db.get(m.CustomerInvitation,result['invitation_id']);row.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.commit()
    client=TestClient(app)
    assert client.post('/api/v1/auth/activate-invitation',json={'token':token(result),'password':'AccessCustomer@123'}).status_code==410
    renewed=admin.post(f'/api/v1/projects/{pid}/users/{uid}/resend',headers=csrf(admin)).json()
    assert admin.post(f'/api/v1/users/{uid}/status',headers=csrf(admin),json={'status':'DISABLED'}).status_code==200
    assert admin.post(f'/api/v1/projects/{pid}/users/{uid}/resend',headers=csrf(admin)).status_code==409
    assert admin.post(f'/api/v1/users/{uid}/status',headers=csrf(admin),json={'status':'ACTIVE'}).status_code==200
    renewed=admin.post(f'/api/v1/projects/{pid}/users/{uid}/resend',headers=csrf(admin)).json()
    assert renewed.get('activation_link')
    assert client.post('/api/v1/auth/activate-invitation',json={'token':token(renewed),'password':'AccessCustomer@123'}).status_code==200


def test_inquiry_structure_and_financial_fields_follow_assignment(access):
    result=assign(access,building_id=access['buildings'][0],permissions=['rooms.manage','reports.view']);client=activate(access,result)
    pid=access['projects'][0]
    with SessionLocal() as db:
        p=db.get(m.Project,pid);owner=db.scalar(select(m.User).where(m.User.role=='ADMIN'))
        inquiry=m.Inquiry(number=f"SCOPED-{access['suffix']}",customer_id=p.customer_id,project_id=pid,building_id=access['buildings'][0],workspace='LIGHTING',owner_id=owner.id,status='DRAFT',estimated_value=1000)
        db.add(inquiry);db.flush();db.add(m.RoomRequirement(inquiry_id=inquiry.id,room_id=access['rooms'][0],product_id=access['products'][0],quantity=2,unit='Nos'));db.commit();iid=inquiry.id
    response=client.get(f'/api/v1/inquiries/{iid}');assert response.status_code==200
    data=response.json();assert [x['id'] for x in data['structure']]==[access['buildings'][0]]
    assert data['estimated_value'] is None and data['activity']==[]
    for path in [f'/api/v1/inquiries/{iid}',f'/api/v1/inquiries/{iid}/boq']:
        value=client.get(path).json();rows=value['boq'] if isinstance(value,dict) else value
        assert rows and not {'rate','line_subtotal','line_total','tax_amount','pricing_explanation'}.intersection(rows[0])
    assert client.get(f"/api/v1/products/{access['products'][0]}").status_code==200
    assert client.get(f"/api/v1/products/{access['products'][1]}").status_code==403


def test_smtp_acceptance_multipart_and_existing_account_notification(access,monkeypatch):
    from app import onboarding
    captured=[]
    class SMTP:
        def __init__(self,*args,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def starttls(self):pass
        def send_message(self,message):captured.append(message)
    monkeypatch.setattr(onboarding.smtplib,'SMTP',SMTP)
    monkeypatch.setattr(settings,'smtp_host','smtp.fixture.invalid')
    result=assign(access,send_invitation=True)
    assert result['smtp_accepted'] and not result['email_delivered'] and result['activation_link'] is None
    assert captured[0].is_multipart() and len(captured[0].get_payload())==2
    plain=captured[0].get_body(preferencelist=('plain',)).get_content()
    link=next(line.split(': ',1)[1] for line in plain.splitlines() if line.startswith('Choose your password: '))
    client=activate(access,{**result,'activation_link':link})
    admin=access['admin']
    second=admin.post(f"/api/v1/projects/{access['projects'][1]}/users",headers=csrf(admin),json={'email':result['user']['email'],'confirm_existing_user':True})
    assert second.status_code==200 and second.json()['smtp_accepted']
    notification=captured[1].get_body(preferencelist=('plain',)).get_content()
    assert 'Use your existing email and password' in notification and 'Temporary password:' not in notification and 'Choose your password:' not in notification
    assert client.post('/api/v1/auth/login',json={'email':result['user']['email'],'password':'AccessCustomer@123'}).status_code==200


def test_pending_second_assignment_preserves_setup_material(access):
    result = assign(access)
    with SessionLocal() as db:
        account = db.get(m.User, result['user_id'])
        original_hash, version = account.password_hash, account.auth_version
    admin = access['admin']
    second = admin.post(f"/api/v1/projects/{access['projects'][1]}/users", headers=csrf(admin), json={
        'existing_user_id': result['user_id'], 'confirm_existing_user': True, 'send_invitation': False})
    assert second.status_code == 200, second.text
    with SessionLocal() as db:
        account = db.get(m.User, result['user_id'])
        assert (account.password_hash, account.auth_version) == (original_hash, version)
    client = activate(access, result)
    assert len(client.get('/api/v1/projects?workspace=LIGHTING').json()) == 2


def test_revoking_temporary_invitation_revokes_credential_and_sessions(access, monkeypatch):
    import app.onboarding as onboarding
    sent = {}
    def send(*args, **kwargs):
        sent.update(kwargs)
        return True
    monkeypatch.setattr(onboarding, 'send_access_email', send)
    result = assign(access, onboarding_method='TEMPORARY_PASSWORD', send_invitation=True)
    client = TestClient(app)
    assert client.post('/api/v1/auth/login', json={'email':result['user']['email'], 'password':sent['temporary_password']}).status_code == 200
    response = access['admin'].post(f"/api/v1/customer-invitations/{result['invitation_id']}/revoke", headers=csrf(access['admin']))
    assert response.status_code == 200, response.text
    assert client.get('/api/v1/auth/me').status_code == 401
    assert client.post('/api/v1/auth/refresh', headers=csrf(client)).status_code == 401
    assert client.post('/api/v1/auth/login', json={'email':result['user']['email'], 'password':sent['temporary_password']}).status_code == 401


def test_empty_application_intersection_denies_headerless_project_access(access):
    result = assign(access)
    client = activate(access, result)
    with SessionLocal() as db:
        membership = db.scalar(select(m.ProjectUser).where(m.ProjectUser.user_id == result['user_id']))
        membership.workspace_scope = ['AUTOMATION']
        db.commit()
    assert client.get('/api/v1/projects').json() == []
    assert client.get(f"/api/v1/projects/{access['projects'][0]}").status_code == 403


def test_archived_room_selection_cannot_be_modified(access):
    result = assign(access)
    client = activate(access, result)
    room = access['rooms'][0]
    with SessionLocal() as db:
        db.get(m.Room, room).status = 'ARCHIVED'
        db.commit()
    response = client.post(f'/api/v1/rooms/{room}/products', headers=csrf(client), json={'product_id':access['products'][0], 'quantity':1})
    assert response.status_code in {404, 409}


def test_building_book_does_not_embed_projectwide_or_unpermitted_documents(access):
    from pypdf import PdfReader
    from app.services import create_quotation_from_inquiry
    result = assign(access, building_id=access['buildings'][0])
    client = activate(access, result)
    with SessionLocal() as db:
        actor = db.scalar(select(m.User).where(m.User.role == 'ADMIN'))
        project = db.get(m.Project, access['projects'][0])
        inquiry = m.Inquiry(number='BOOK-PRIVATE-'+access['suffix'], customer_id=project.customer_id,
            project_id=project.id, owner_id=actor.id, workspace='LIGHTING', is_project_wide=True)
        db.add(inquiry)
        db.add(m.ProjectDocument(project_id=project.id, title='Private all-building plan', document_type='PLAN',
            storage_key='private.pdf', file_name='private.pdf', mime_type='application/pdf', size_bytes=1))
        db.flush()
        db.add(m.RoomRequirement(inquiry_id=inquiry.id, room_id=access['rooms'][1], product_id=access['products'][0], quantity=1, unit='Nos'))
        db.flush()
        quote = create_quotation_from_inquiry(db, inquiry, actor.id)
        number = quote.number
        inquiry_number = inquiry.number
        db.commit()
    response = client.get(f"/api/v1/projects/{access['projects'][0]}/book.pdf?workspace=LIGHTING")
    assert response.status_code == 200, response.text
    text = '\n'.join(page.extract_text() for page in PdfReader(BytesIO(response.content)).pages)
    assert 'Private all-building plan' not in text
    assert number not in text
    assert inquiry_number not in text
    with SessionLocal() as db:
        membership = db.scalar(select(m.ProjectUser).where(m.ProjectUser.user_id == result['user_id']))
        membership.building_id = None
        membership.permissions = ['reports.view']
        db.commit()
    response = client.get(f"/api/v1/projects/{access['projects'][0]}/book.pdf?workspace=LIGHTING")
    assert response.status_code == 200
    text = '\n'.join(page.extract_text() for page in PdfReader(BytesIO(response.content)).pages)
    assert 'Private all-building plan' not in text
    assert number not in text


def test_assignment_to_disabled_account_is_saved_without_reactivation(access):
    result = assign(access)
    admin = access['admin']
    uid = result['user_id']
    assert admin.post(f'/api/v1/users/{uid}/status', headers=csrf(admin), json={'status':'DISABLED'}).status_code == 200
    response = admin.post(f"/api/v1/projects/{access['projects'][1]}/users", headers=csrf(admin), json={
        'existing_user_id':uid, 'confirm_existing_user':True, 'send_invitation':False})
    assert response.status_code == 200 and response.json()['warning']
    with SessionLocal() as db:
        assert db.get(m.User,uid).status == 'DISABLED'
        assert db.scalar(select(m.ProjectUser.id).where(m.ProjectUser.project_id == access['projects'][1], m.ProjectUser.user_id == uid))


def test_access_profile_cannot_be_labelled_as_admin(access):
    result = assign(access)
    response = access['admin'].patch(f"/api/v1/projects/{access['projects'][0]}/users/{result['user_id']}", headers=csrf(access['admin']), json={'role':'ADMIN'})
    assert response.status_code == 422


def test_account_operations_ignore_disallowed_application_link(access):
    result = assign(access)
    client = activate(access, result)
    with SessionLocal() as db:
        db.get(m.User, result['user_id']).workspaces = ['AUTOMATION']
        db.commit()
    headers = {'X-Application':'LIGHTING'}
    assert client.get('/api/v1/auth/me', headers=headers).status_code == 200
    assert client.get('/api/v1/projects', headers=headers).status_code == 403
