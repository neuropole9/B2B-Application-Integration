"""Model catalogue endpoints. Existing product endpoints remain SKU adapters."""
from __future__ import annotations
from decimal import Decimal
from typing import Any
import csv
import io
import json
import re
import hashlib
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, File, Form, UploadFile, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from . import models as m
from .db import get_db
from .deps import get_current_user, ensure_workspace, require_csrf
from .api import admin_required, product_out
from .services import audit
from .catalog_api import _record_prices, _safe_content, _natural_model_key
from .media_access import require_catalogue, catalogue_visible, project_product_visible
from .catalogue_service import (canonical_code, definitions, normalize_value, validate_values, save_model_values,
    get_effective_specs, effective_media, signature, preview_variants, assert_publishable, TYPES, GROUPS, field_error)

router=APIRouter(prefix='/api/v1',tags=['product models'])

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')

def govern(user):
    if user.role!='SUPER_ADMIN': raise HTTPException(403,'Only SUPER_ADMIN can change catalogue definitions and family templates')

def family_for(db,user,family_id):
    family=db.get(m.ProductFamily,family_id)
    if not family: raise HTTPException(404,'Product family not found')
    ensure_workspace(user,family.workspace)
    return family

def model_for(db,user,model_id,write=False,lock=False):
    query=select(m.ProductModel).where(m.ProductModel.id==model_id)
    if lock: query=query.with_for_update()
    model=db.scalar(query)
    if not model: raise HTTPException(404,'Product model not found')
    ensure_workspace(user,model.workspace)
    if write: admin_required(user)
    elif not catalogue_visible(db,user,model.workspace):
        if not project_product_visible(db,user,[x.id for x in model.variants],model.workspace): raise HTTPException(403,'Model access denied')
    elif user.role not in {'ADMIN','SUPER_ADMIN'} and (model.status!='ACTIVE' or model.family.status!='ACTIVE'): raise HTTPException(404,'Product model not published')
    return model

def commit(db):
    try: db.commit()
    except IntegrityError as exc:
        db.rollback(); raise HTTPException(409,'Model number, SKU, or variation combination already exists') from exc

def flush(db):
    try: getattr(db,'flush')()
    except IntegrityError as exc:
        db.rollback();raise HTTPException(409,'Model number, SKU, variation combination, or media assignment already exists') from exc

def definition_out(row):
    return {key:getattr(row,key) for key in ('id','attribute_id','spec_key','label','data_type','unit','allowed_units',
        'allowed_values','default_value','required','group_name','sort_order','variation_axis','filterable','comparable',
        'searchable','show_in_catalogue','show_in_quotation_pdf','show_in_project_book','show_in_technical_pdf')}

class AttributeIn(Strict):
    code:str=Field(min_length=1,max_length=80)
    name:str=Field(min_length=1,max_length=120)
    data_type:str
    description:str|None=Field(default=None,max_length=500)
    group_name:str='GENERAL'
    default_unit:str|None=None
    allowed_units:list[str]=[]
    allowed_options:list[str]=[]
    searchable:bool=True
    filterable:bool=True
    comparable:bool=True
    @field_validator('data_type')
    @classmethod
    def type_valid(cls,v):
        if v.lower() not in TYPES: raise ValueError('Unsupported attribute type')
        return v.lower()
    @field_validator('group_name')
    @classmethod
    def group_valid(cls,v):
        if v.upper() not in GROUPS: raise ValueError('Unsupported specification group')
        return v.upper()

@router.get('/catalogue/attributes')
def attributes(db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    admin_required(user)
    return [{c.name:getattr(row,c.name) for c in m.CatalogueAttribute.__table__.columns}
        for row in db.scalars(select(m.CatalogueAttribute).where(m.CatalogueAttribute.status=='ACTIVE').order_by(m.CatalogueAttribute.name))]

@router.post('/catalogue/attributes',dependencies=[Depends(require_csrf)])
def add_attribute(body:AttributeIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    govern(user);data=body.model_dump();data['code']=canonical_code(data['code'])
    if not re.fullmatch('[a-z][a-z0-9_]{0,79}',data['code']): field_error('code','Use a letter followed by letters, numbers, or underscores')
    if db.scalar(select(m.CatalogueAttribute.id).where(m.CatalogueAttribute.code==data['code'])): raise HTTPException(409,'This attribute already exists; reuse it in the family template')
    if body.default_unit and body.allowed_units and body.default_unit not in body.allowed_units: field_error('default_unit','Default unit must be an allowed unit')
    row=m.CatalogueAttribute(**data);db.add(row);flush(db);audit(db,user.id,'catalogue.attribute.created','catalogue_attribute',row.id);commit(db)
    return {'id':row.id,**data}

@router.put('/catalogue/attributes/{attribute_id}',dependencies=[Depends(require_csrf)])
def update_attribute(attribute_id:str,body:AttributeIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    govern(user);row=db.get(m.CatalogueAttribute,attribute_id)
    if not row: raise HTTPException(404,'Attribute not found')
    bindings=db.scalars(select(m.ProductSpecDefinition).where(m.ProductSpecDefinition.attribute_id==row.id)).all()
    data=body.model_dump();data['code']=canonical_code(data['code'])
    if bindings and (data['code']!=row.code or data['data_type']!=row.data_type): field_error('data_type','A bound attribute’s code and type cannot change; create a new property and migrate values explicitly')
    if any(set(d.allowed_values or [])-set(data['allowed_options']) for d in bindings): field_error('allowed_options','Options currently used by family templates cannot be removed')
    if any(set(d.allowed_units or [])-set(data['allowed_units']) for d in bindings): field_error('allowed_units','Units currently used by family templates cannot be removed')
    for key,value in data.items(): setattr(row,key,value)
    audit(db,user.id,'catalogue.attribute.updated','catalogue_attribute',row.id);commit(db)
    return {'id':row.id,**data}

class BindingIn(Strict):
    attribute_id:str
    required:bool=False
    sort_order:int=0
    variation_axis:bool=False
    default_value:Any=None
    allowed_options:list[str]|None=None
    show_in_catalogue:bool=True
    show_in_quotation_pdf:bool=True
    show_in_project_book:bool=True
    show_in_technical_pdf:bool=True
    filterable:bool|None=None
    comparable:bool|None=None

@router.get('/product-families/{family_id}/attributes')
def family_attributes(family_id:str,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    family=family_for(db,user,family_id);require_catalogue(db,user,family.workspace)
    return [definition_out(x) for x in definitions(db,family)]

@router.post('/product-families/{family_id}/attributes',dependencies=[Depends(require_csrf)])
def bind_attribute(family_id:str,body:BindingIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    govern(user);family=family_for(db,user,family_id);attribute=db.get(m.CatalogueAttribute,body.attribute_id)
    if not attribute or attribute.status!='ACTIVE': field_error('attribute_id','Choose an active attribute')
    options=body.allowed_options if body.allowed_options is not None else attribute.allowed_options
    if attribute.allowed_options and set(options)-set(attribute.allowed_options): field_error('allowed_options','Family options must come from the attribute library')
    row=db.scalar(select(m.ProductSpecDefinition).where(m.ProductSpecDefinition.product_family_id==family.id,
        m.ProductSpecDefinition.spec_key==attribute.code))
    if row:
        for item in [*db.scalars(select(m.ProductSpecValue).where(m.ProductSpecValue.definition_id==row.id)),*db.scalars(select(m.ProductModelValue).where(m.ProductModelValue.definition_id==row.id))]:
            value=(item.value or {}).get('value');values=value if isinstance(value,list) else [value]
            if row.data_type in {'single_select','multi_select'} and options and any(x is not None and x not in options for x in values): field_error('allowed_options','Options in existing products cannot be removed')
    if not row:
        row=m.ProductSpecDefinition(workspace=family.workspace,category_id=family.category_id,product_family_id=family.id,
            spec_key=attribute.code,label=attribute.name,data_type=attribute.data_type,attribute_id=attribute.id,
            unit=attribute.default_unit,allowed_units=attribute.allowed_units,group_name=attribute.group_name,searchable=attribute.searchable)
        db.add(row)
    for key,value in body.model_dump(exclude={'attribute_id','allowed_options','default_value','filterable','comparable'}).items(): setattr(row,key,value)
    row.allowed_values=options;row.filterable=attribute.filterable if body.filterable is None else body.filterable
    row.comparable=attribute.comparable if body.comparable is None else body.comparable
    if body.default_value is not None: row.default_value=normalize_value(row,body.default_value)
    elif 'default_value' in body.model_fields_set: row.default_value=None
    row.status='ACTIVE';flush(db)
    for published in db.scalars(select(m.ProductModel).where(m.ProductModel.family_id==family.id,m.ProductModel.status=='ACTIVE')): assert_publishable(db,published)
    audit(db,user.id,'catalogue.family_template.updated','product_family',family.id,{'attribute_id':attribute.id});commit(db)
    return definition_out(row)

@router.delete('/product-families/{family_id}/attributes/{definition_id}',dependencies=[Depends(require_csrf)])
def archive_binding(family_id:str,definition_id:str,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    govern(user);family=family_for(db,user,family_id);row=db.get(m.ProductSpecDefinition,definition_id)
    if not row or row.product_family_id!=family.id: raise HTTPException(404,'Family attribute not found')
    if db.scalar(select(m.ProductModel.id).where(m.ProductModel.family_id==family.id,m.ProductModel.status=='ACTIVE')): field_error('attribute','Unpublish affected models before changing their template')
    row.status='ARCHIVED';audit(db,user.id,'catalogue.family_template.archived','product_family',family.id,{'definition_id':row.id});commit(db)
    return {'archived':True}

class ModelIn(Strict):
    family_id:str
    name:str=Field(min_length=1,max_length=180)
    model_number:str=Field(min_length=1,max_length=100)
    internal_name:str|None=Field(default=None,max_length=180)
    brand:str=Field(default='AlphaNumeric',max_length=100)
    manufacturer:str|None=Field(default=None,max_length=120)
    description:str|None=None
    short_description:str|None=Field(default=None,max_length=500)
    warranty:str|None=Field(default=None,max_length=120)
    lead_time_days:int|None=Field(default=None,ge=0)
    minimum_order_quantity:Decimal=Field(default=1,gt=0)
    tax_rate:Decimal=Field(default=18,ge=0,le=100)
    sku_template:str=Field(default='{MODEL}',min_length=1,max_length=255)
    variation_axes:list[str]|None=None
    common_specs:dict[str,Any]={}
    status:str=Field(default='DRAFT',pattern='^(DRAFT|ACTIVE|ARCHIVED)$')

class ModelPatch(Strict):
    name:str|None=Field(default=None,min_length=1,max_length=180)
    model_number:str|None=Field(default=None,min_length=1,max_length=100)
    internal_name:str|None=Field(default=None,max_length=180)
    brand:str|None=Field(default=None,min_length=1,max_length=100)
    manufacturer:str|None=Field(default=None,max_length=120)
    description:str|None=None
    short_description:str|None=Field(default=None,max_length=500)
    warranty:str|None=Field(default=None,max_length=120)
    lead_time_days:int|None=Field(default=None,ge=0)
    minimum_order_quantity:Decimal|None=Field(default=None,gt=0)
    tax_rate:Decimal|None=Field(default=None,ge=0,le=100)
    common_specs:dict[str,Any]|None=None
    status:str|None=Field(default=None,pattern='^(DRAFT|ACTIVE|ARCHIVED)$')
    sort_order:int|None=None
    sku_template:str|None=Field(default=None,min_length=1,max_length=255)
    variation_axes:list[str]|None=None

def configure_axes(db,model,axes):
    known={x.spec_key:x for x in definitions(db,model.family)}
    if len(set(axes))!=len(axes) or any(x not in known or not known[x].variation_axis for x in axes): field_error('variation_axes','Choose distinct family-approved variation attributes')
    if model.variants and axes!=model.variation_axes: field_error('variation_axes','Variation axes cannot change after SKUs exist; duplicate the model for a new structure')
    model.variation_axes=axes

def model_out(db,model,user,detailed=False):
    admin=user.role in {'ADMIN','SUPER_ADMIN'}
    variants=[x for x in model.variants if x.status!='DELETED' and (admin or x.status=='ACTIVE')]
    if not catalogue_visible(db,user,model.workspace): variants=[x for x in variants if project_product_visible(db,user,[x.id],model.workspace)]
    images=sorted([x for x in model.media if x.archived_at is None and x.upload_status=='READY' and x.media_type=='image'],key=lambda x:(not x.is_primary,x.sort_order))
    if not images and variants: images=[x for x in effective_media(variants[0]) if x.media_type=='image' or (x.media_type or '').startswith('image/')]
    result={key:getattr(model,key) for key in ('id','workspace','family_id','name','model_number','brand','manufacturer','description',
        'short_description','status','warranty','lead_time_days','sku_template','variation_axes','sort_order','created_at','updated_at')}
    result.update(family_name=model.family.name,category_id=model.family.category_id,category=model.family.category.name,
        variant_count=len(variants),primary_image_url=f'/api/v1/product-media/{images[0].id}/file' if images else None)
    from .catalogue_service import display_value
    result['variation_summary']={key:sorted({display_value({'value':(v.specs or {}).get(key),'unit':None}) for v in variants if (v.specs or {}).get(key) is not None},key=_natural_model_key)[:12] for key in (model.variation_axes or [])}
    if admin or user.role in {'SALES_MANAGER','SALES_EXECUTIVE','ACCOUNTS'}:
        prices=[float(x.price) for x in variants];result.update(price_min=min(prices) if prices else None,price_max=max(prices) if prices else None)
    if detailed:
        visible_defs=[d for d in definitions(db,model.family) if admin or d.show_in_catalogue]
        result['common_specs']={d.spec_key:next((x.value['value'] for x in model.values if x.definition_id==d.id),None) for d in visible_defs}
        result['attributes']=[definition_out(x) for x in visible_defs]
        result['variants']=[product_out(x,admin,admin) for x in variants]
        all_media=[*model.media,*[x for v in variants for x in v.media],*[x for x in model.family.media if not x.product_id and not x.product_model_id]]
        result['media']=[{key:getattr(x,key) for key in ('id','product_id','product_model_id','document_type','media_type','alt_text','caption','sort_order','is_primary','storage_provider','provider_file_id','original_filename','mime_type','file_size','checksum_sha256')}|{'url':f'/api/v1/product-media/{x.id}/file','scope':'VARIANT' if x.product_id else 'MODEL' if x.product_model_id else 'FAMILY'} for x in all_media if not x.archived_at]
        required={d.spec_key:d.label for d in definitions(db,model.family) if d.required}
        missing=[]
        for v in variants:
            resolved={x['code'] for x in get_effective_specs(db,v)}
            missing.extend(f'{v.sku}: {label}' for key,label in required.items() if key not in resolved)
        if not images: missing.append('Primary image missing')
        total=max(1,len(required)*len(variants)+1)
        result['completeness']={'percent':max(0,round(100*(total-len(missing))/total)),'missing':missing}
        if admin:
            result.update(internal_name=model.internal_name,tax_rate=float(model.tax_rate),minimum_order_quantity=float(model.minimum_order_quantity))
    return result

@router.get('/product-models')
def list_models(workspace:str,family_id:str|None=None,category_id:str|None=None,q:str='',status:str|None=None,
                page:int=Query(1,ge=1),page_size:int=Query(24,ge=1,le=100),filters:str|None=None,
                db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    ws=workspace.upper();ensure_workspace(user,ws);require_catalogue(db,user,ws)
    query=select(m.ProductModel).join(m.ProductFamily,m.ProductFamily.id==m.ProductModel.family_id).where(m.ProductModel.workspace==ws)
    if family_id: family_for(db,user,family_id);query=query.where(m.ProductModel.family_id==family_id)
    if category_id: query=query.where(m.ProductFamily.category_id==category_id)
    if user.role not in {'ADMIN','SUPER_ADMIN'}: query=query.where(m.ProductModel.status=='ACTIVE',m.ProductFamily.status=='ACTIVE')
    elif status: query=query.where(m.ProductModel.status==status)
    if q.strip():
        term=f'%{q.strip()}%'
        sku_models=select(m.Product.product_model_id).where(or_(m.Product.sku.ilike(term),m.Product.variant_name.ilike(term)))
        variant_value_models=select(m.Product.product_model_id).join(m.ProductSpecValue,m.ProductSpecValue.product_id==m.Product.id).join(
            m.ProductSpecDefinition,m.ProductSpecDefinition.id==m.ProductSpecValue.definition_id).where(
                m.Product.workspace==ws,m.ProductSpecDefinition.searchable.is_(True),m.ProductSpecValue.value['value'].as_string().ilike(term))
        model_value_models=select(m.ProductModelValue.product_model_id).join(m.ProductSpecDefinition,
            m.ProductSpecDefinition.id==m.ProductModelValue.definition_id).where(m.ProductSpecDefinition.workspace==ws,
                m.ProductSpecDefinition.searchable.is_(True),m.ProductModelValue.value['value'].as_string().ilike(term))
        query=query.join(m.Category,m.Category.id==m.ProductFamily.category_id).where(or_(m.ProductModel.name.ilike(term),
            m.ProductModel.model_number.ilike(term),m.ProductModel.brand.ilike(term),m.ProductFamily.name.ilike(term),m.Category.name.ilike(term),
            m.ProductModel.id.in_(sku_models),m.ProductModel.id.in_(variant_value_models),m.ProductModel.id.in_(model_value_models)))
    if not filters:
        identities=db.execute(query.with_only_columns(m.ProductModel.id,m.ProductModel.model_number,m.ProductModel.sort_order,maintain_column_froms=True)).all()
        identities.sort(key=lambda x:(x.sort_order,_natural_model_key(x.model_number),x.id))
        total=len(identities);page_ids=[x.id for x in identities[(page-1)*page_size:page*page_size]]
        query=query.where(m.ProductModel.id.in_(page_ids))
    rows=db.scalars(query.options(selectinload(m.ProductModel.family).selectinload(m.ProductFamily.category),
        selectinload(m.ProductModel.family).selectinload(m.ProductFamily.media),
        selectinload(m.ProductModel.variants).selectinload(m.Product.media),selectinload(m.ProductModel.values),selectinload(m.ProductModel.media))).all()
    rows.sort(key=lambda x:(x.sort_order,_natural_model_key(x.model_number),x.id))
    if filters:
        if not family_id: field_error('filters','Select a family before filtering by specifications')
        try: selected=json.loads(filters)
        except (ValueError,TypeError): field_error('filters','Filters must be an object')
        if not isinstance(selected,dict): field_error('filters','Filters must be an object')
        family_defs=definitions(db,family_for(db,user,family_id))
        allowed={d.spec_key for d in family_defs if d.filterable}
        if set(selected)-allowed: field_error('filters','Filter contains attributes not configured for this family')
        typed_values={}
        variant_ids=[v.id for row in rows for v in row.variants]
        for stored in db.scalars(select(m.ProductSpecValue).where(m.ProductSpecValue.product_id.in_(variant_ids))): typed_values.setdefault(stored.product_id,{})[stored.definition_id]=stored.value
        def matches(variant):
            values={s['code']:s['value'] for s in get_effective_specs(db,variant,definition_rows=family_defs,variant_values=typed_values.get(variant.id,{}))}
            for key,wanted in selected.items():
                value=values.get(key)
                if isinstance(value,dict) and 'amount' in value:
                    if isinstance(wanted,dict):
                        if str(value.get('unit'))!=str(wanted.get('unit')): return False
                        wanted=wanted.get('amount',wanted.get('value'))
                    try:
                        if Decimal(str(value['amount']))!=Decimal(str(wanted)): return False
                    except (ArithmeticError,ValueError,TypeError): return False
                elif isinstance(value,list):
                    if str(wanted).casefold() not in [str(x).casefold() for x in value]: return False
                elif str(value).casefold()!=str(wanted).casefold(): return False
            return True
        rows=[r for r in rows if any(matches(v) for v in r.variants)]
    if filters: total=len(rows);rows=rows[(page-1)*page_size:page*page_size]
    return {'items':[model_out(db,x,user) for x in rows],'total':total,'page':page,'pages':max(1,(total+page_size-1)//page_size)}

@router.post('/product-models',dependencies=[Depends(require_csrf)])
def create_model(body:ModelIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    admin_required(user);family=family_for(db,user,body.family_id)
    data=body.model_dump(exclude={'common_specs','variation_axes','status'});data['description']=_safe_content(data['description'])
    model=m.ProductModel(**data,workspace=family.workspace,status='DRAFT',created_by=user.id,updated_by=user.id)
    model.family=family;configure_axes(db,model,body.variation_axes if body.variation_axes is not None else [d.spec_key for d in definitions(db,family) if d.variation_axis]);db.add(model)
    try: flush(db)
    except IntegrityError: db.rollback();raise HTTPException(409,'Model number already exists')
    save_model_values(db,model,body.common_specs)
    if body.status=='ACTIVE': assert_publishable(db,model)
    model.status=body.status
    audit(db,user.id,'product_model.created','product_model',model.id);commit(db)
    return model_out(db,model,user,True)

@router.get('/product-models/{model_id}')
def get_model(model_id:str,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    return model_out(db,model_for(db,user,model_id),user,True)

@router.patch('/product-models/{model_id}',dependencies=[Depends(require_csrf)])
def update_model(model_id:str,body:ModelPatch,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    model=model_for(db,user,model_id,True,True)
    if body.common_specs is not None: save_model_values(db,model,body.common_specs)
    if body.variation_axes is not None: configure_axes(db,model,body.variation_axes)
    changes=body.model_dump(exclude_unset=True,exclude={'common_specs','variation_axes'})
    if any(changes.get(k) is None for k in ['name','model_number','brand','status','tax_rate','minimum_order_quantity','sort_order','sku_template'] if k in changes): field_error('model','Required model fields cannot be null')
    for key,value in changes.items(): setattr(model,key,_safe_content(value) if key=='description' else value)
    if model.status=='ACTIVE': assert_publishable(db,model)
    if body.status:
        for variant in model.variants:
            if variant.status=='DELETED': continue
            if body.status=='ARCHIVED' or variant.status!='ARCHIVED': variant.status=body.status
    model.updated_by=user.id;audit(db,user.id,'product_model.updated','product_model',model.id,{'fields':sorted(changes)});commit(db)
    return model_out(db,model,user,True)

class GenerateIn(Strict):
    axes:dict[str,list[Any]]={}
    commit:bool=False
    selected:list[str]|None=None
    sku_overrides:dict[str,str]={}

@router.post('/product-models/{model_id}/generate-variants',dependencies=[Depends(require_csrf)])
def generate(model_id:str,body:GenerateIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    model=model_for(db,user,model_id,True,body.commit)
    rows=preview_variants(db,model,body.axes)
    if not body.commit: return {'count':len(rows),'variants':rows}
    if body.selected is None: field_error('selected','Confirm selected combinations before generating SKUs')
    chosen=set(body.selected);known={x['signature'] for x in rows}
    if chosen-known or set(body.sku_overrides)-chosen: field_error('selected','Selection contains an unknown combination')
    created=[]
    for row in rows:
        if row['signature'] not in chosen or row['exists']: continue
        sku=body.sku_overrides.get(row['signature'],row['sku']).strip()
        if not sku or len(sku)>80: field_error('sku','SKU must contain 1–80 characters')
        if db.scalar(select(m.Product.id).where(func.lower(m.Product.sku)==sku.lower())): raise HTTPException(409,f'SKU {sku} already exists')
        product=m.Product(workspace=model.workspace,family_id=model.family_id,category_id=model.family.category_id,
            product_model_id=model.id,sku=sku,name=model.name,model_number=model.model_number,brand=model.brand,
            variant_name=sku,status='DRAFT',specs=row['specs'],variation_signature=row['signature'],
            tax_rate=model.tax_rate,minimum_order_quantity=model.minimum_order_quantity,price=0,images=[])
        db.add(product);flush(db);created.append(product.id)
        defs={d.spec_key:d for d in definitions(db,model.family)}
        for key,value in row['specs'].items():
            db.add(m.ProductSpecValue(product_id=product.id,definition_id=defs[key].id,value=normalize_value(defs[key],value)))
    audit(db,user.id,'product_model.variants.generated','product_model',model.id,{'count':len(created)});commit(db)
    db.expire(model,['variants']);return {'created':created,'model':model_out(db,model,user,True)}

@router.get('/product-models/{model_id}/variants')
def variants(model_id:str,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    model=model_for(db,user,model_id)
    return model_out(db,model,user,True)['variants']

@router.get('/product-variants/{variant_id}/effective-specifications')
def effective(variant_id:str,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    variant=db.get(m.Product,variant_id)
    if not variant: raise HTTPException(404,'SKU not found')
    ensure_workspace(user,variant.workspace)
    if not catalogue_visible(db,user,variant.workspace) and not project_product_visible(db,user,[variant.id],variant.workspace): raise HTTPException(403,'SKU access denied')
    return get_effective_specs(db,variant,'show_in_catalogue')

class BulkIn(Strict):
    variant_ids:list[str]=Field(min_length=1,max_length=500)
    price:Decimal|None=Field(default=None,ge=0)
    warranty:str|None=Field(default=None,max_length=120)
    status:str|None=Field(default=None,pattern='^(DRAFT|ACTIVE|ARCHIVED)$')
    on_hand:Decimal|None=Field(default=None,ge=0)
    image_id:str|None=None

@router.patch('/product-models/{model_id}/variants/bulk',dependencies=[Depends(require_csrf)])
def bulk(model_id:str,body:BulkIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    model=model_for(db,user,model_id,True,True);known={x.id:x for x in model.variants}
    if set(body.variant_ids)-set(known): raise HTTPException(422,'Every selected SKU must belong to this model')
    changes=body.model_dump(exclude_unset=True,exclude={'variant_ids','image_id'})
    if any(v is None for k,v in changes.items() if k!='warranty'): field_error('bulk','Price, stock, and status cannot be null')
    for vid in body.variant_ids:
        variant=known[vid]
        for key,value in changes.items(): setattr(variant,key,value)
        _record_prices(db,variant,changes,user.id)
    if body.status=='ACTIVE': assert_publishable(db,model)
    if body.image_id:
        image=db.get(m.ProductMedia,body.image_id)
        if not image or image.workspace!=model.workspace or image.product_model_id!=model.id or image.archived_at: field_error('image_id','Choose an image belonging to this model')
        # A logical media row references the same provider bytes, never a physical file copy.
        for vid in body.variant_ids:
            for old in known[vid].media: old.is_primary=False
            data={c.name:getattr(image,c.name) for c in m.ProductMedia.__table__.columns if c.name not in {'id','storage_key','provider_file_id','product_id','product_model_id','created_at','updated_at','is_primary','source_media_id'}}
            alias=m.ProductMedia(**data,product_id=vid,storage_key=f'alias/{vid}/{image.id}',provider_file_id=None,is_primary=True,source_media_id=image.id)
            # Shared images are inherited by model; explicit variant assignment uses a stable source reference.
            db.add(alias)
    audit(db,user.id,'product_model.variants.bulk_updated','product_model',model.id,{'variant_ids':body.variant_ids,'fields':sorted(changes)});commit(db)
    return {'updated':len(set(body.variant_ids))}

class DuplicateIn(Strict):
    name:str=Field(min_length=1,max_length=180)
    model_number:str=Field(min_length=1,max_length=100)
    copy_common_specs:bool=True
    copy_variants:bool=False
    copy_media:bool=False
    copy_documents:bool=False
    copy_commercial:bool=False
    copy_pricing:bool=False

class DuplicateVariantIn(Strict):
    sku:str=Field(min_length=1,max_length=80)
    specs:dict[str,Any]=Field(default_factory=dict)
    copy_pricing:bool=False
    copy_commercial:bool=False

@router.post('/product-variants/{variant_id}/duplicate',dependencies=[Depends(require_csrf)])
def duplicate_variant(variant_id:str,body:DuplicateVariantIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    admin_required(user);source=db.get(m.Product,variant_id)
    if not source or not source.product_model_id: raise HTTPException(404,'Model SKU not found')
    model=model_for(db,user,source.product_model_id,True,True)
    normalized=validate_values(db,model.family,{**(source.specs or {}),**body.specs})
    values={key:item['value'] for key,item in normalized.items()}
    if any(not values.get(key) for key in model.variation_axes): field_error('specs','Every variation axis requires a value')
    if db.scalar(select(m.Product.id).where(func.lower(m.Product.sku)==body.sku.strip().lower())): raise HTTPException(409,'SKU already exists')
    product=m.Product(workspace=model.workspace,category_id=model.family.category_id,family_id=model.family_id,
        product_model_id=model.id,sku=body.sku.strip(),name=model.name,model_number=model.model_number,brand=model.brand,
        unit=source.unit,status='DRAFT',specs=values,images=[],price=source.price if body.copy_pricing else 0,
        variation_signature=signature({key:values[key] for key in model.variation_axes}) if model.variation_axes else signature({}))
    if body.copy_commercial:
        for key in ('warranty','lead_time_days','minimum_order_quantity','tax_rate'): setattr(product,key,getattr(source,key))
    db.add(product);flush(db)
    from .catalogue_service import save_variant_values
    save_variant_values(db,product,values)
    if body.copy_pricing: _record_prices(db,product,{'price':product.price},user.id)
    audit(db,user.id,'product_model.variant.duplicated','product_model',model.id,{'source_id':source.id,'variant_id':product.id,'copy_pricing':body.copy_pricing})
    commit(db);return product_out(product)

@router.post('/product-models/{model_id}/duplicate',dependencies=[Depends(require_csrf)])
def duplicate(model_id:str,body:DuplicateIn,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    source=model_for(db,user,model_id,True)
    target=m.ProductModel(workspace=source.workspace,family_id=source.family_id,name=body.name,model_number=body.model_number,
        brand=source.brand,manufacturer=source.manufacturer,description=source.description,short_description=source.short_description,
        sku_template=source.sku_template,variation_axes=source.variation_axes,status='DRAFT',created_by=user.id)
    if body.copy_commercial:
        for key in ('warranty','lead_time_days','minimum_order_quantity','tax_rate'): setattr(target,key,getattr(source,key))
    db.add(target)
    try: flush(db)
    except IntegrityError: db.rollback();raise HTTPException(409,'Model number already exists')
    if body.copy_common_specs:
        for row in source.values: db.add(m.ProductModelValue(product_model_id=target.id,definition_id=row.definition_id,value=row.value))
    if body.copy_variants:
        for index,v in enumerate(v for v in source.variants if v.status!='DELETED'):
            new=m.Product(workspace=target.workspace,category_id=source.family.category_id,family_id=source.family_id,
                product_model_id=target.id,sku=f'{body.model_number[:40]}-{index+1}-{target.id[:8]}',name=target.name,
                model_number=target.model_number,brand=target.brand,specs=v.specs,variation_signature=v.variation_signature,
                status='DRAFT',price=v.price if body.copy_pricing else 0,images=[])
            db.add(new);flush(db)
            from .catalogue_service import save_variant_values
            save_variant_values(db,new,new.specs)
            if body.copy_pricing: _record_prices(db,new,{'price':new.price},user.id)
    for media in source.media:
        if media.archived_at or not (body.copy_media if media.media_type=='image' else body.copy_documents): continue
        data={c.name:getattr(media,c.name) for c in m.ProductMedia.__table__.columns if c.name not in {'id','storage_key','provider_file_id','product_id','product_model_id','created_at','updated_at','source_media_id'}}
        db.add(m.ProductMedia(**data,product_model_id=target.id,storage_key=f'alias/{target.id}/{media.id}',provider_file_id=None,source_media_id=media.id))
    audit(db,user.id,'product_model.duplicated','product_model',target.id,{'source_id':source.id,'copy_pricing':body.copy_pricing});commit(db)
    return model_out(db,target,user,True)

@router.get('/product-models/{model_id}/history')
def history(model_id:str,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    model=model_for(db,user,model_id,True)
    ids=[model.id]+[x.id for x in model.variants]+[x.id for x in model.media]
    rows=db.scalars(select(m.AuditLog).where(m.AuditLog.entity_id.in_(ids)).order_by(m.AuditLog.created_at.desc()).limit(300))
    return [{'id':x.id,'actor_id':x.actor_id,'actor':db.get(m.User,x.actor_id).name if x.actor_id and db.get(m.User,x.actor_id) else None,
        'action':x.action,'created_at':x.created_at,'details':x.metadata_json} for x in rows]

DOCUMENT_TYPES={'Datasheet','Drawing','IES','Certificate','Installation','Warranty','Other'}

def catalogue_folder(model,variant=None,document_type=None):
    # Stable IDs keep existing Drive objects reachable after display names change.
    family=model.family;category=family.category
    parts=['ProductCatalog',category.parent_id or category.id,category.id,model.id]
    parts+=['Variants',variant.id] if variant else ['Common']
    parts+=[{'Datasheet':'Datasheets','Drawing':'Drawings','Certificate':'Certificates'}.get(document_type,document_type or 'Images')]
    return '/'.join(parts)

@router.post('/product-models/{model_id}/media',dependencies=[Depends(require_csrf)])
async def model_media(model_id:str,file:UploadFile=File(...),alt_text:str=Form(''),
        document_type:str|None=Form(None),variant_id:str|None=Form(None),
        db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    from .config import settings
    from .media_storage import get_media_provider,safe_component
    from .release5_api import validate_image
    model=model_for(db,user,model_id,True)
    variant=db.get(m.Product,variant_id) if variant_id else None
    if variant_id and (not variant or variant.product_model_id!=model.id): field_error('variant_id','Choose a SKU belonging to this model')
    if document_type and document_type not in DOCUMENT_TYPES: field_error('document_type','Choose a supported document class')
    count=db.scalar(select(func.count(m.ProductMedia.id)).where(
        m.ProductMedia.product_id==variant.id if variant else m.ProductMedia.product_model_id==model.id,
        m.ProductMedia.archived_at.is_(None))) or 0
    if count>=settings.media_max_files_per_product: raise HTTPException(409,'Media attachment limit reached')
    data=await file.read(settings.media_max_bytes+1)
    if not data or len(data)>settings.media_max_bytes: field_error('file','File is empty or exceeds the configured upload limit')
    width=height=None
    if not document_type: mime,width,height,_=validate_image(data,file.content_type)
    elif data.startswith(b'%PDF-') and file.content_type in {'application/pdf','application/octet-stream'}: mime='application/pdf'
    elif document_type=='IES' and data.lstrip().startswith((b'IESNA:',b'IES:')) and file.content_type in {'text/plain','application/octet-stream'}: mime='text/plain'
    else: field_error('file','Upload a genuine PDF document or an IES photometric file')
    checksum=hashlib.sha256(data).hexdigest()
    duplicate=db.scalar(select(m.ProductMedia.id).where(m.ProductMedia.checksum_sha256==checksum,
        m.ProductMedia.product_id==variant.id if variant else m.ProductMedia.product_model_id==model.id,
        m.ProductMedia.archived_at.is_(None)))
    if duplicate: raise HTTPException(409,'This file is already attached')
    provider=get_media_provider()
    filename=safe_component(file.filename or ('document.pdf' if document_type else 'image'))
    try: stored=provider.upload(data,filename=filename,workspace=model.workspace,product_folder=catalogue_folder(model,variant,document_type),mime_type=mime)
    except Exception as exc: raise HTTPException(503,'Media storage is temporarily unavailable; retry upload') from exc
    try:
        row=m.ProductMedia(product_family_id=model.family_id,product_model_id=None if variant else model.id,
            product_id=variant.id if variant else None,document_type=document_type,storage_key=stored.storage_key,
            workspace=model.workspace,storage_provider=settings.media_storage_provider.lower(),provider_file_id=stored.file_id,
            provider_parent_id=stored.parent_id,original_filename=filename,stored_filename=filename,
            mime_type=mime,media_type='document' if document_type else 'image',file_size=stored.size,
            checksum_sha256=stored.checksum,alt_text=alt_text.strip()[:255] or model.name,
            sort_order=count,is_primary=not document_type and not any(x.media_type=='image' and not x.archived_at and x.product_id==(variant.id if variant else None) for x in (variant.media if variant else model.media)),width=width,height=height,uploaded_by=user.id)
        db.add(row);flush(db);audit(db,user.id,'product_model.media.uploaded','product_media',row.id,{'model_id':model.id,'document_type':document_type});commit(db)
    except Exception:
        db.rollback();provider.delete(stored.file_id,stored.storage_key);raise
    return {'id':row.id,'url':f'/api/v1/product-media/{row.id}/file'}

def csv_safe(value):
    text=str(value if value is not None else '')
    return "'"+text if text.lstrip().startswith(('=','+','-','@')) else text

@router.post('/product-media/{media_id}/replace',dependencies=[Depends(require_csrf)])
async def replace_model_media(media_id:str,file:UploadFile=File(...),db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    admin_required(user);old=db.get(m.ProductMedia,media_id)
    if not old or old.archived_at: raise HTTPException(404,'Attachment not found')
    ensure_workspace(user,old.workspace)
    product=db.get(m.Product,old.product_id) if old.product_id else None
    model_id=old.product_model_id or (product.product_model_id if product else None)
    if not model_id: field_error('media','Replace legacy family attachments through the advanced family editor')
    model_for(db,user,model_id,True)
    # Create a new immutable object first. Old quotations and clones keep the old object ID.
    result=await model_media(model_id,file,old.alt_text,old.document_type,old.product_id,db,user)
    replacement=db.get(m.ProductMedia,result['id']);replacement.sort_order=old.sort_order;replacement.is_primary=old.is_primary
    old.archived_at=datetime.now(timezone.utc);old.upload_status='ARCHIVED';old.is_primary=False
    audit(db,user.id,'product_model.media.replaced','product_model',model_id,{'old_media_id':old.id,'new_media_id':replacement.id})
    commit(db);return result

@router.get('/product-families/{family_id}/import-template')
def import_template(family_id:str,format:str='csv',db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    admin_required(user);family=family_for(db,user,family_id)
    headers=['model_number','model_name','sku','variant_name','price']+[x.spec_key for x in definitions(db,family)]
    if format=='xlsx':
        from openpyxl import Workbook
        workbook=Workbook();sheet=workbook.active;sheet.title='Products';sheet.append(headers)
        help_sheet=workbook.create_sheet('Instructions');help_sheet.append(['Application',family.workspace]);help_sheet.append(['Family',family.name])
        help_sheet.append(['Attribute','Type','Required','Unit','Allowed options'])
        for d in definitions(db,family): help_sheet.append([csv_safe(d.spec_key),d.data_type,'Yes' if d.required else 'No',csv_safe(d.unit),csv_safe(' | '.join(d.allowed_values or []))])
        output=io.BytesIO();workbook.save(output)
        return Response(output.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="family-template.xlsx"'})
    if format!='csv': field_error('format','Choose CSV or XLSX')
    output=io.StringIO();csv.writer(output).writerow(headers)
    return Response(output.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="family-template.csv"'})

def read_import(data,filename):
    if len(data)>5_000_000: field_error('file','Import file must be at most 5 MB')
    if filename.lower().endswith('.xlsx'):
        import zipfile
        from xml.etree.ElementTree import ParseError
        from openpyxl.utils.exceptions import InvalidFileException
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(x.file_size for x in archive.infolist())>30_000_000: field_error('file','Spreadsheet expands beyond the supported size')
                for entry in archive.infolist():
                    if entry.filename.endswith('.xml') and re.search(br'<!\s*(DOCTYPE|ENTITY)',archive.read(entry),re.I): field_error('file','Spreadsheet XML declarations are not permitted')
            from openpyxl import load_workbook
            workbook=load_workbook(io.BytesIO(data),read_only=True,data_only=False)
            sheet=workbook['Products'] if 'Products' in workbook.sheetnames else workbook.active
            cells=sheet.iter_rows();head=next(cells);headers=[str(c.value or '').strip() for c in head]
            rows=[]
            for row in cells:
                if len(rows)>=500: field_error('file','Import at most 500 rows at a time')
                if any(c.data_type=='f' for c in row): field_error('file','Spreadsheet formulas are not permitted')
                if any(c.value is not None for c in row): rows.append(dict(zip(headers,[c.value for c in row])))
            workbook.close()
        except (ValueError,KeyError,OSError,zipfile.BadZipFile,StopIteration,ParseError,InvalidFileException) as exc: field_error('file','Upload a valid XLSX template')
    elif filename.lower().endswith('.csv'):
        try:
            reader=csv.DictReader(io.StringIO(data.decode('utf-8-sig')));headers=reader.fieldnames or [];rows=[]
            for row in reader:
                if len(rows)>=500: field_error('file','Import at most 500 rows at a time')
                rows.append(row)
        except (UnicodeError,csv.Error): field_error('file','Upload a valid UTF-8 CSV template')
    else: field_error('file','Upload a CSV or XLSX family template')
    if len(set(headers))!=len(headers): field_error('file','Column names must be unique')
    return headers,rows

@router.post('/product-families/{family_id}/imports',dependencies=[Depends(require_csrf)])
async def import_products(family_id:str,file:UploadFile=File(...),commit_import:bool=Form(False),
        db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    admin_required(user);family=family_for(db,user,family_id)
    headers,rows=read_import(await file.read(5_000_001),file.filename or '')
    defs={d.spec_key:d for d in definitions(db,family)}
    base={'model_number','model_name','sku','variant_name','price'}
    if set(headers)-(base|set(defs)): field_error('file','Unknown columns: '+', '.join(sorted(set(headers)-(base|set(defs)))))
    if {'model_number','model_name','sku'}-set(headers): field_error('file','Model number, model name, and SKU columns are required')
    if not rows: field_error('file','Add at least one product row')
    errors=[];normalized=[];seen_skus=set();seen_combos=set();model_names={}
    for index,row in enumerate(rows,2):
        try:
            number=str(row.get('model_number') or '').strip();name=str(row.get('model_name') or '').strip();sku=str(row.get('sku') or '').strip()
            if not number or not name or not sku or len(number)>100 or len(name)>180 or len(sku)>80: field_error('model_number','Enter model number, model name, and SKU within field limits')
            if sku.lower() in seen_skus or db.scalar(select(m.Product.id).where(func.lower(m.Product.sku)==sku.lower())): field_error('sku',f'SKU {sku} already exists')
            seen_skus.add(sku.lower())
            existing=db.scalar(select(m.ProductModel).where(m.ProductModel.workspace==family.workspace,m.ProductModel.model_number==number))
            if existing and existing.family_id!=family.id: field_error('model_number','Existing model belongs to another family')
            if existing and existing.name!=name: field_error('model_name','Use the existing model name or edit the model before importing')
            if number in model_names and model_names[number]!=name: field_error('model_name','Rows for one model must use the same model name')
            model_names[number]=name
            price=Decimal(str(row.get('price') or 0))
            if not price.is_finite() or price<0: field_error('price','Price must be a non-negative number')
            values={}
            for key,d in defs.items():
                raw=row.get(key)
                if d.data_type=='multi_select' and isinstance(raw,str): raw=[x.strip() for x in raw.split('|') if x.strip()]
                if d.data_type=='measurement' and isinstance(raw,str) and raw.strip():
                    match=re.fullmatch(r'([+-]?\d+(?:\.\d+)?)\s*([A-Za-z°%0-9/-]+)?',raw.strip())
                    if not match: field_error(key,'Use a numeric value followed by an allowed unit')
                    raw={'amount':match[1],'unit':match[2] or d.unit}
                value=normalize_value(d,raw,required=d.required)
                if value['value'] is not None: values[key]=value['value']
            axes=existing.variation_axes if existing else [d.spec_key for d in defs.values() if d.variation_axis]
            sig=signature({key:values.get(key) for key in axes}) if axes else None
            if axes and any(key not in values for key in axes): field_error('specs','Every variation axis requires a value')
            if sig and ((number,sig) in seen_combos or (existing and db.scalar(select(m.Product.id).where(m.Product.product_model_id==existing.id,m.Product.variation_signature==sig)))): field_error('specs','Duplicate variation combination')
            seen_combos.add((number,sig))
            normalized.append({'model_number':number,'model_name':name,'sku':sku,'variant_name':str(row.get('variant_name') or sku),
                'price':str(price),'specs':values,'axes':axes,'signature':sig})
        except HTTPException as exc: errors.append({'row':index,'errors':exc.detail})
        except (ValueError,TypeError,ArithmeticError): errors.append({'row':index,'errors':[{'loc':['price'],'msg':'Enter a valid numeric price'}]})
    if errors: return {'valid':False,'errors':errors,'count':0,'imported':0}
    if not commit_import: return {'valid':True,'count':len(normalized),'rows':normalized,'errors':[],'imported':0}
    models={}
    for row in normalized:
        number=row['model_number']
        model=models.get(number) or db.scalar(select(m.ProductModel).where(m.ProductModel.workspace==family.workspace,m.ProductModel.model_number==number).with_for_update())
        if not model:
            model=m.ProductModel(workspace=family.workspace,family_id=family.id,name=row['model_name'],model_number=number,
                brand=family.brand,status='DRAFT',variation_axes=row['axes'],created_by=user.id);db.add(model);flush(db)
        models[number]=model
    # Hoist values shared by all imported SKUs of a new model, avoiding repeated common values.
    for number,model in models.items():
        group=[r for r in normalized if r['model_number']==number]
        if model.variants: continue
        common={key:group[0]['specs'][key] for key in group[0]['specs'] if key not in model.variation_axes and all(r['specs'].get(key)==group[0]['specs'][key] for r in group)}
        save_model_values(db,model,common)
        for r in group:
            for key in common: r['specs'].pop(key)
    for row in normalized:
        model=models[row['model_number']]
        product=m.Product(workspace=family.workspace,category_id=family.category_id,family_id=family.id,product_model_id=model.id,
            sku=row['sku'],name=model.name,model_number=model.model_number,variant_name=row['variant_name'],brand=model.brand,
            price=Decimal(row['price']),specs=row['specs'],variation_signature=row['signature'],status='DRAFT',images=[])
        db.add(product);flush(db);_record_prices(db,product,{'price':product.price},user.id)
        for key,value in row['specs'].items(): db.add(m.ProductSpecValue(product_id=product.id,definition_id=defs[key].id,value=normalize_value(defs[key],value)))
    audit(db,user.id,'catalogue.import.committed','product_family',family.id,{'count':len(normalized)});commit(db)
    return {'valid':True,'errors':[],'count':len(normalized),'imported':len(normalized)}

@router.get('/product-models/{model_id}/export')
def export_model(model_id:str,db:Session=Depends(get_db),user:m.User=Depends(get_current_user)):
    model=model_for(db,user,model_id,True);defs=definitions(db,model.family)
    output=io.StringIO();writer=csv.writer(output);writer.writerow(['model_number','model_name','sku','variant_name','price']+[d.spec_key for d in defs])
    for variant in model.variants:
        values={x['code']:x for x in get_effective_specs(db,variant,'show_in_exports')}
        from .catalogue_service import display_value
        writer.writerow([csv_safe(model.model_number),csv_safe(model.name),csv_safe(variant.sku),csv_safe(variant.variant_name),csv_safe(variant.price)]+
            [csv_safe(display_value(values[d.spec_key])) if d.spec_key in values else '' for d in defs])
    return Response(output.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="product-model.csv"'})
