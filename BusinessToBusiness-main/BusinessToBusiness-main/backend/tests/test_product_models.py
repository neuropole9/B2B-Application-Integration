import csv
import io
import pytest
from sqlalchemy import select,func,delete
from app import models as m
from app.db import SessionLocal
from tests.test_deployment_rbac import owners,csrf

@pytest.fixture
def catalogue(owners):
    (super_admin,admin,other),ids,suffix=owners
    def send(client,path,data):
        response=client.post('/api/v1'+path,headers=csrf(client),json=data)
        assert response.status_code==200,response.text
        return response.json()
    category=send(super_admin,'/catalogue/categories',{'workspace':'LIGHTING','name':'Downlights '+suffix})
    family=send(super_admin,'/product-families',{'workspace':'LIGHTING','category_id':category['id'],'name':'Downlight template '+suffix})
    specs=[('wattage','Wattage','measurement','W',[],True,'ELECTRICAL'),('cct','CCT','measurement','K',[],True,'OPTICAL'),
        ('body_color','Body Color','single_select',None,['White','Black'],True,'MECHANICAL'),('cri','CRI','number',None,[],False,'OPTICAL'),
        ('ip_rating','IP Rating','single_select',None,['IP20','IP65'],False,'ENVIRONMENT'),
        ('input_voltage','Input Voltage','text',None,[],False,'ELECTRICAL'),('warranty','Warranty','text',None,[],False,'COMMERCIAL'),
        ('beam_angle','Beam Angle','decimal','°',[],False,'OPTICAL')]
    library=super_admin.get('/api/v1/catalogue/attributes').json()
    for index,(code,name,kind,unit,options,axis,group) in enumerate(specs):
        existing=next((x for x in library if x['code']==code),None)
        attribute=existing or send(super_admin,'/catalogue/attributes',{'code':code,'name':name,'data_type':kind,'default_unit':unit,
            'allowed_units':[unit] if unit else [],'allowed_options':options,'group_name':group})
        send(super_admin,f"/product-families/{family['id']}/attributes",{'attribute_id':attribute['id'],'variation_axis':axis,
            'required':code!='beam_angle','sort_order':index})
    model=send(admin,'/product-models',{'family_id':family['id'],'name':'Architectural Downlight','model_number':'DLP1-'+suffix,
        'variation_axes':['wattage','cct','body_color'],'sku_template':'{MODEL}-{WATTAGE}-{CCT}-{COLOR}',
        'common_specs':{'cri':90,'ip_rating':'IP20','input_voltage':'220-240V','warranty':'5 years'}})
    axes={'wattage':[{'amount':6,'unit':'W'},{'amount':9,'unit':'W'}],
        'cct':[{'amount':3000,'unit':'K'},{'amount':4000,'unit':'K'}],'body_color':['White','Black']}
    yield dict(super=super_admin,admin=admin,other=other,family=family,model=model,axes=axes,ids=ids,suffix=suffix,send=send)
    # Isolate catalogue fixtures from the legacy suite's broad product queries.
    with SessionLocal() as db:
        model_ids=select(m.ProductModel.id).where(m.ProductModel.family_id==family['id'])
        product_ids=select(m.Product.id).where(m.Product.family_id==family['id'])
        db.execute(delete(m.QuotationItem).where(m.QuotationItem.product_id.in_(product_ids)))
        db.execute(delete(m.RoomRequirement).where(m.RoomRequirement.product_id.in_(product_ids)))
        db.execute(delete(m.RoomProduct).where(m.RoomProduct.product_id.in_(product_ids)))
        db.execute(delete(m.ProductMedia).where(m.ProductMedia.product_family_id==family['id']))
        db.execute(delete(m.ProductPriceHistory).where(m.ProductPriceHistory.product_id.in_(product_ids)))
        db.execute(delete(m.ProductSpecValue).where(m.ProductSpecValue.product_id.in_(product_ids)))
        db.execute(delete(m.ProductModelValue).where(m.ProductModelValue.product_model_id.in_(model_ids)))
        db.execute(delete(m.Product).where(m.Product.family_id==family['id']))
        db.execute(delete(m.ProductModel).where(m.ProductModel.family_id==family['id']))
        db.execute(delete(m.ProductSpecDefinition).where(m.ProductSpecDefinition.product_family_id==family['id']))
        db.execute(delete(m.ProductFamily).where(m.ProductFamily.id==family['id']))
        db.execute(delete(m.Category).where(m.Category.id==category['id']))
        db.commit()

def generate(catalogue):
    c=catalogue;path=f"/product-models/{c['model']['id']}/generate-variants"
    preview=c['send'](c['admin'],path,{'axes':c['axes']})
    return c['send'](c['admin'],path,{'axes':c['axes'],'commit':True,'selected':[x['signature'] for x in preview['variants']]})

def test_eight_skus_common_values_not_duplicated_and_publish(catalogue):
    c=catalogue;result=generate(c)
    assert len(result['created'])==8
    rows=result['model']['variants']
    assert any(x['sku'].endswith('-6W-3000K-WH') for x in rows)
    with SessionLocal() as db:
        assert db.scalar(select(func.count(m.ProductModelValue.id)).where(m.ProductModelValue.product_model_id==c['model']['id']))==4
        for vid in result['created']:
            product=db.get(m.Product,vid)
            assert set(product.specs)=={'wattage','cct','body_color'}
            assert product.family_id==c['family']['id']
    effective=c['admin'].get(f"/api/v1/product-variants/{rows[0]['id']}/effective-specifications").json()
    assert len(effective)==7
    assert {x['code']:x['source'] for x in effective}['cri']=='MODEL'
    assert {x['code']:x['source'] for x in effective}['wattage']=='VARIANT'
    published=c['admin'].patch(f"/api/v1/product-models/{c['model']['id']}",headers=csrf(c['admin']),json={'status':'ACTIVE'})
    assert published.status_code==200,published.text
    assert all(x['status']=='ACTIVE' for x in published.json()['variants'])

def test_preview_requires_explicit_selection_and_repeated_commit_idempotent(catalogue):
    c=catalogue;path=f"/api/v1/product-models/{c['model']['id']}/generate-variants"
    response=c['admin'].post(path,headers=csrf(c['admin']),json={'axes':c['axes'],'commit':True})
    assert response.status_code==422
    first=generate(c);second=generate(c)
    assert len(first['created'])==8 and second['created']==[]

def test_axes_units_options_unknown_and_signature_collision(catalogue):
    c=catalogue
    bad=dict(c['axes']);bad['wattage']=[{'amount':6,'unit':'V'}]
    response=c['admin'].post(f"/api/v1/product-models/{c['model']['id']}/generate-variants",headers=csrf(c['admin']),json={'axes':bad})
    assert response.status_code==422 and 'unsupported unit' in response.text
    result=generate(c);a,b=result['created'][:2]
    with SessionLocal() as db: specs=dict(db.get(m.Product,b).specs)
    response=c['admin'].patch(f'/api/v1/product-variants/{a}',headers=csrf(c['admin']),json={'specs':specs})
    assert response.status_code==409,response.text
    response=c['admin'].patch(f'/api/v1/product-variants/{a}',headers=csrf(c['admin']),json={'specs':{'invented':1}})
    assert response.status_code==422
    assert response.json()['detail'][0]['code']=='UNKNOWN_SPECIFICATION'
    response=c['admin'].patch(f'/api/v1/product-variants/{a}',headers=csrf(c['admin']),json={'specs':{'body_color':'Purple'}})
    assert response.status_code==422

def test_super_admin_governance_and_application_isolation(catalogue):
    c=catalogue;admin=c['admin']
    assert admin.post('/api/v1/catalogue/attributes',headers=csrf(admin),json={'code':'new_attribute','name':'New','data_type':'text'}).status_code==403
    assert admin.post('/api/v1/product-families',headers=csrf(admin),json={'workspace':'LIGHTING','category_id':c['family']['category_id'],'name':'Unauthorized'}).status_code==403
    assert admin.post('/api/v1/catalogue/categories',headers=csrf(admin),json={'workspace':'LIGHTING','name':'Unauthorized'}).status_code==403
    assert admin.get(f"/api/v1/product-models/{c['model']['id']}",headers={'X-Application':'AUTOMATION'}).status_code==403
    with SessionLocal() as db:
        actor=db.scalar(select(m.User).where(m.User.email==f"rbac-{c['suffix']}-1@example.com"));actor.workspaces=['AUTOMATION'];db.commit()
    assert admin.get(f"/api/v1/product-models/{c['model']['id']}").status_code==403
    assert admin.patch(f"/api/v1/product-models/{c['model']['id']}",headers=csrf(admin),json={'name':'Cross app'}).status_code==403

def test_alias_library_and_duplicate_model_number(catalogue):
    c=catalogue
    result=c['super'].post('/api/v1/catalogue/attributes',headers=csrf(c['super']),json={'code':'Watts','name':'Watts','data_type':'measurement'})
    assert result.status_code==409
    result=c['admin'].post('/api/v1/product-models',headers=csrf(c['admin']),json={'family_id':c['family']['id'],'name':'Duplicate','model_number':c['model']['model_number']})
    assert result.status_code==409

def test_duplicate_has_fresh_ids_skus_no_price_unless_selected(catalogue):
    c=catalogue;result=generate(c)
    c['admin'].patch(f"/api/v1/product-models/{c['model']['id']}/variants/bulk",headers=csrf(c['admin']),json={'variant_ids':result['created'],'price':850})
    clone=c['send'](c['admin'],f"/product-models/{c['model']['id']}/duplicate",{'name':'Copy','model_number':'COPY-'+c['suffix'],'copy_variants':True})
    assert len(clone['variants'])==8
    assert {x['id'] for x in clone['variants']}.isdisjoint(result['created'])
    assert all(x['price']==0 and x['barcode'] is None for x in clone['variants'])

def test_archive_retains_skus_price_history_and_historical_references(catalogue):
    c=catalogue;result=generate(c);vid=result['created'][0]
    response=c['admin'].patch(f"/api/v1/product-models/{c['model']['id']}/variants/bulk",headers=csrf(c['admin']),json={'variant_ids':[vid],'price':'850.50'})
    assert response.status_code==200,response.text
    archived=c['admin'].patch(f"/api/v1/product-models/{c['model']['id']}",headers=csrf(c['admin']),json={'status':'ARCHIVED'})
    assert archived.status_code==200
    assert c['admin'].get(f'/api/v1/product-variants/{vid}/prices').json()[0]['amount']==850.5
    with SessionLocal() as db: assert db.get(m.Product,vid).status=='ARCHIVED'

def test_single_sku_and_publish_required_values(catalogue):
    c=catalogue;single=c['send'](c['admin'],'/product-models',{'family_id':c['family']['id'],'name':'Single','model_number':'ONE-'+c['suffix'],'variation_axes':[]})
    preview=c['send'](c['admin'],f"/product-models/{single['id']}/generate-variants",{'axes':{}})
    assert preview['count']==1
    result=c['send'](c['admin'],f"/product-models/{single['id']}/generate-variants",{'axes':{},'commit':True,'selected':[preview['variants'][0]['signature']]})
    assert len(result['created'])==1
    response=c['admin'].patch(f"/api/v1/product-models/{single['id']}",headers=csrf(c['admin']),json={'status':'ACTIVE'})
    assert response.status_code==422

def test_transactional_import_errors_and_dynamic_template(catalogue):
    c=catalogue;admin=c['admin'];path=f"/api/v1/product-families/{c['family']['id']}/imports"
    template=admin.get(f"/api/v1/product-families/{c['family']['id']}/import-template").text
    assert 'wattage' in template and 'body_color' in template
    header=template.strip();row=['IMPORT-'+c['suffix'],'Imported model','IMPORT-SKU-'+c['suffix'],'6W White','800','6 W','3000 K','White','90','IP20','220-240V','5 years','30']
    output=io.StringIO();writer=csv.writer(output);writer.writerow(header.split(','));writer.writerow(row);writer.writerow(row)
    result=admin.post(path,headers=csrf(admin),files={'file':('products.csv',output.getvalue().encode(),'text/csv')},data={'commit_import':'true'})
    assert result.status_code==200,result.text
    assert result.json()['valid'] is False and result.json()['imported']==0
    with SessionLocal() as db: assert not db.scalar(select(m.Product.id).where(m.Product.sku==row[2]))

def test_model_media_inheritance_metadata_and_shared_clone(catalogue):
    from PIL import Image
    c=catalogue;result=generate(c);buffer=io.BytesIO();Image.new('RGB',(20,20),'white').save(buffer,format='PNG')
    response=c['admin'].post(f"/api/v1/product-models/{c['model']['id']}/media",headers=csrf(c['admin']),files={'file':('model.png',buffer.getvalue(),'image/png')})
    assert response.status_code==200,response.text
    mid=response.json()['id']
    detail=c['admin'].get(f"/api/v1/product-models/{c['model']['id']}").json()
    assert all(x['primary_image_url']==response.json()['url'] for x in detail['variants'])
    metadata=detail['media'][0];assert metadata['checksum_sha256'] and metadata['storage_provider']=='local'
    assert c['admin'].get(response.json()['url']).content==buffer.getvalue()
    assigned=c['admin'].patch(f"/api/v1/product-models/{c['model']['id']}/variants/bulk",headers=csrf(c['admin']),json={'variant_ids':[result['created'][0]],'image_id':mid})
    assert assigned.status_code==200,assigned.text
    detail=c['admin'].get(f"/api/v1/product-models/{c['model']['id']}").json()
    assert c['admin'].get(detail['variants'][0]['primary_image_url']).content==buffer.getvalue()
    clone=c['send'](c['admin'],f"/product-models/{c['model']['id']}/duplicate",{'name':'Shared clone','model_number':'MEDIA-'+c['suffix'],'copy_media':True})
    assert c['admin'].get(clone['media'][0]['url']).content==buffer.getvalue()
    document=c['admin'].post(f"/api/v1/product-models/{c['model']['id']}/media",headers=csrf(c['admin']),data={'document_type':'Datasheet','variant_id':result['created'][1]},files={'file':('sheet.pdf',b'%PDF-1.4\n% test document','application/pdf')})
    assert document.status_code==200,document.text
    updated=c['admin'].get(f"/api/v1/product-models/{c['model']['id']}").json()
    second=next(x for x in updated['variants'] if x['id']==result['created'][1])
    assert second['primary_image_url']==response.json()['url']
    replacement=io.BytesIO();Image.new('RGB',(24,24),'blue').save(replacement,format='PNG')
    changed=c['admin'].post(f'/api/v1/product-media/{mid}/replace',headers=csrf(c['admin']),files={'file':('new.png',replacement.getvalue(),'image/png')})
    assert changed.status_code==200,changed.text
    assert c['admin'].get(changed.json()['url']).content==replacement.getvalue()
    assert c['admin'].get(clone['media'][0]['url']).content==buffer.getvalue()

def test_model_history(catalogue):
    c=catalogue
    response=c['admin'].get(f"/api/v1/product-models/{c['model']['id']}/history")
    assert response.status_code==200,response.text
    assert any(x['action']=='product_model.created' for x in response.json())

def test_valid_csv_and_excel_import_hoist_shared_values(catalogue):
    from openpyxl import Workbook
    c=catalogue;admin=c['admin'];fid=c['family']['id']
    headers=admin.get(f'/api/v1/product-families/{fid}/import-template').text.strip().split(',')
    for format in ['csv','xlsx']:
        records=[]
        for i,color in enumerate(['White','Black']):
            record={'model_number':f'IMPORT-{format}-{c["suffix"]}','model_name':'Imported Downlight',
                'sku':f'IM-{format}-{i}-{c["suffix"]}','variant_name':color,'price':'900.25',
                'wattage':'6 W','cct':'3000 K','body_color':color,'cri':90,'ip_rating':'IP20',
                'input_voltage':'220-240V','warranty':'5 years','beam_angle':30}
            records.append([record.get(k,'') for k in headers])
        if format=='csv':
            output=io.StringIO();writer=csv.writer(output);writer.writerow(headers);writer.writerows(records);data=output.getvalue().encode();mime='text/csv'
        else:
            workbook=Workbook();sheet=workbook.active;sheet.title='Products';sheet.append(headers)
            for record in records: sheet.append(record)
            output=io.BytesIO();workbook.save(output);data=output.getvalue();mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response=admin.post(f'/api/v1/product-families/{fid}/imports',headers=csrf(admin),files={'file':('products.'+format,data,mime)},data={'commit_import':'true'})
        assert response.status_code==200,response.text
        assert response.json()['valid'] and response.json()['imported']==2,response.text
        with SessionLocal() as db:
            model=db.scalar(select(m.ProductModel).where(m.ProductModel.model_number==f'IMPORT-{format}-{c["suffix"]}'))
            assert len(model.values)==5
            assert all(set(v.specs)=={'wattage','cct','body_color'} for v in model.variants)

def test_effective_default_model_override_and_typed_search(catalogue):
    c=catalogue;result=generate(c);vid=result['created'][0]
    response=c['admin'].patch(f'/api/v1/product-variants/{vid}',headers=csrf(c['admin']),json={'specs':{'cri':95}})
    assert response.status_code==200,response.text
    assert response.json()['specs']['cri']==95
    rows=c['admin'].get('/api/v1/product-models',params={'workspace':'LIGHTING','q':'220-240V'}).json()['items']
    assert c['model']['id'] in {x['id'] for x in rows}
    with SessionLocal() as db:
        d=db.scalar(select(m.ProductSpecDefinition).where(m.ProductSpecDefinition.product_family_id==c['family']['id'],m.ProductSpecDefinition.spec_key=='beam_angle'))
        d.default_value={'value':'36','unit':'°','type':'decimal'};db.commit()
    effective=c['admin'].get(f'/api/v1/product-variants/{vid}/effective-specifications').json()
    assert next(x for x in effective if x['code']=='beam_angle')['source']=='FAMILY_DEFAULT'
    assert next(x for x in effective if x['code']=='cri')['source']=='VARIANT'

def test_full_sku_room_quote_pdf_and_snapshot_survives_product_edit(catalogue):
    from pypdf import PdfReader
    c=catalogue;result=generate(c);vid=result['created'][0];admin=c['admin']
    assert admin.patch(f"/api/v1/product-models/{c['model']['id']}/variants/bulk",headers=csrf(admin),json={'variant_ids':result['created'],'price':850,'on_hand':200}).status_code==200
    assert admin.patch(f"/api/v1/product-models/{c['model']['id']}",headers=csrf(admin),json={'status':'ACTIVE'}).status_code==200
    with SessionLocal() as db: customer_id=db.get(m.Project,c['ids']['project']).customer_id
    inquiry=c['send'](admin,'/inquiries',{'workspace':'LIGHTING','customer_id':customer_id,'project_name':'Catalogue acceptance '+c['suffix'],
        'building_name':'Acceptance Tower','floors':1,'room_names':['Reception'],'requirements':[{'product_id':vid,'quantity':2,'apply_all_rooms':True}]})
    quote=c['send'](admin,f"/inquiries/{inquiry['id']}/quotation",{})
    assert quote['grand_total']==2006
    assert quote['items'][0]['product_id']==vid
    snapshot=quote['items'][0]['catalogue_snapshot'];assert len(snapshot['effective_specs'])==7
    old_voltage=next(x for x in snapshot['effective_specs'] if x['code']=='input_voltage')['value']
    assert old_voltage=='220-240V'
    assert admin.patch(f"/api/v1/product-models/{c['model']['id']}",headers=csrf(admin),json={'common_specs':{'input_voltage':'100-120V'},'name':'Edited catalogue name'}).status_code==200
    response=admin.get(f"/api/v1/quotations/{quote['id']}/pdf");assert response.status_code==200,response.text
    text=' '.join(page.extract_text() for page in PdfReader(io.BytesIO(response.content)).pages)
    assert '220-240V' in text and '100-120V' not in text
    assert c['model']['model_number'] in text
    response=admin.get(f"/api/v1/projects/{inquiry['project']['id']}/book.pdf");assert response.status_code==200,response.text

def test_formula_export_and_spreadsheet_formulas_rejected(catalogue):
    from openpyxl import Workbook
    c=catalogue;generate(c)
    assert c['admin'].patch(f"/api/v1/product-models/{c['model']['id']}",headers=csrf(c['admin']),json={'name':'=Untrusted()'}).status_code==200
    export=c['admin'].get(f"/api/v1/product-models/{c['model']['id']}/export").text
    assert "'=Untrusted()" in export
    workbook=Workbook();sheet=workbook.active;sheet.append(['model_number','model_name','sku']);sheet.append(['F','Formula','=1+1'])
    buffer=io.BytesIO();workbook.save(buffer)
    response=c['admin'].post(f"/api/v1/product-families/{c['family']['id']}/imports",headers=csrf(c['admin']),files={'file':('formula.xlsx',buffer.getvalue(),'application/octet-stream')})
    assert response.status_code==422 and 'formulas' in response.text

def test_measurement_filter_and_variant_duplicate_are_scoped(catalogue):
    c=catalogue;result=generate(c);source=result['model']['variants'][0]
    with SessionLocal() as db:
        definition=db.scalar(select(m.ProductSpecDefinition).where(m.ProductSpecDefinition.product_family_id==c['family']['id'],m.ProductSpecDefinition.spec_key=='wattage'))
        definition.filterable=True;db.commit()
    import json
    found=c['admin'].get('/api/v1/product-models',params={'workspace':'LIGHTING','family_id':c['family']['id'],'filters':json.dumps({'wattage':'6'})})
    assert found.status_code==200 and found.json()['total']==1,found.text
    empty=c['admin'].get('/api/v1/product-models',params={'workspace':'LIGHTING','family_id':c['family']['id'],'filters':json.dumps({'wattage':'18'})})
    assert empty.status_code==200 and empty.json()['total']==0
    duplicate=c['admin'].post(f"/api/v1/product-variants/{source['id']}/duplicate",headers=csrf(c['admin']),json={'sku':'CLONE-'+c['suffix'],'specs':{'wattage':{'amount':18,'unit':'W'}}})
    assert duplicate.status_code==200,duplicate.text
    assert duplicate.json()['price']==0 and duplicate.json()['barcode'] is None
    conflict=c['admin'].post(f"/api/v1/product-variants/{source['id']}/duplicate",headers=csrf(c['admin']),json={'sku':'CLASH-'+c['suffix']})
    assert conflict.status_code==409,conflict.text

def test_malformed_spreadsheet_returns_field_error(catalogue):
    import io,zipfile
    c=catalogue;data=io.BytesIO()
    with zipfile.ZipFile(data,'w') as archive: archive.writestr('[Content_Types].xml','<broken>')
    response=c['admin'].post(f"/api/v1/product-families/{c['family']['id']}/imports",headers=csrf(c['admin']),files={'file':('broken.xlsx',data.getvalue(),'application/octet-stream')})
    assert response.status_code==422,response.text
