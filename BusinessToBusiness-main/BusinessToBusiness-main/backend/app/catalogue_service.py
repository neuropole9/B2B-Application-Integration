"""Catalogue inheritance, scoped validation and deterministic SKU generation."""
from __future__ import annotations
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import itertools
import json
import math
import re
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import object_session
from . import models as m

ALIASES = {'watt':'wattage','watts':'wattage','power_wattage':'wattage',
    'colour_temperature':'cct','color_temperature':'cct','colour':'body_color','body_colour':'body_color'}
TYPES = {'text','long_text','integer','number','decimal','boolean','single_select','multi_select','date','measurement'}
GROUPS = {'GENERAL','ELECTRICAL','OPTICAL','MECHANICAL','ENVIRONMENT','CONTROL','LIFETIME','COMMERCIAL'}

def canonical_code(value):
    code = re.sub(r'[^a-z0-9]+', '_', value.lower()).strip('_')
    return ALIASES.get(code, code)

def field_error(key, message, code='INVALID_SPECIFICATION'):
    raise HTTPException(422, [{'loc':['body','specs',key], 'msg':message, 'code':code}])

def definitions(db, family):
    rows = db.scalars(select(m.ProductSpecDefinition).where(
        m.ProductSpecDefinition.workspace == family.workspace,
        m.ProductSpecDefinition.category_id == family.category_id,
        m.ProductSpecDefinition.product_family_id.in_([family.id]) |
            m.ProductSpecDefinition.product_family_id.is_(None),
        m.ProductSpecDefinition.status == 'ACTIVE').order_by(m.ProductSpecDefinition.sort_order)).all()
    # A family-specific binding overrides the category binding for the same property.
    result = {}
    for row in sorted(rows, key=lambda x: x.product_family_id is not None):
        result[canonical_code(row.spec_key)] = row
    return sorted(result.values(), key=lambda x: (x.group_name or 'GENERAL', x.sort_order, x.label))

def normalize_value(definition, raw, required=False):
    key = definition.spec_key
    if raw in (None, '', []):
        if required: field_error(key, f'{definition.label} is required')
        return {'value':None, 'unit':definition.unit, 'type':definition.data_type}
    kind = definition.data_type.lower()
    try:
        if kind in {'integer','number','decimal'}:
            numeric = Decimal(str(raw))
            if not numeric.is_finite(): raise ValueError()
            if kind == 'integer':
                if numeric != numeric.to_integral_value(): raise ValueError()
                value = int(numeric)
            else: value = str(numeric) if kind == 'decimal' else float(numeric)
        elif kind == 'boolean':
            if isinstance(raw, bool): value = raw
            elif str(raw).lower() in {'true','false','yes','no','1','0'}: value = str(raw).lower() in {'true','yes','1'}
            else: raise ValueError()
        elif kind == 'multi_select':
            if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw): raise ValueError()
            value = list(dict.fromkeys(raw))
        elif kind == 'measurement':
            if not isinstance(raw, dict): raw = {'amount':raw, 'unit':definition.unit}
            if set(raw) - {'amount','value','unit'}: raise ValueError()
            numeric = Decimal(str(raw.get('amount', raw.get('value'))))
            if not numeric.is_finite(): raise ValueError()
            unit = raw.get('unit') or definition.unit
            if not unit or (definition.allowed_units and unit not in definition.allowed_units):
                field_error(key, f'{definition.label} uses an unsupported unit')
            value = {'amount':format(numeric.normalize(),'f'), 'unit':unit}
        elif kind == 'date': value = date.fromisoformat(str(raw)).isoformat()
        else:
            if not isinstance(raw, (str,int,float)): raise ValueError()
            value = str(raw).strip()
            if len(value) > 10000: raise ValueError()
        if kind in {'integer','number','decimal','measurement'}:
            if definition.min_value is not None and numeric < definition.min_value: field_error(key, f'{definition.label} is below the minimum')
            if definition.max_value is not None and numeric > definition.max_value: field_error(key, f'{definition.label} exceeds the maximum')
        allowed = definition.allowed_values or []
        check = value if isinstance(value, list) else [] if isinstance(value, dict) else [value]
        if allowed and any(str(x) not in allowed for x in check): field_error(key, f'{definition.label} contains an unsupported option')
        return {'value':value, 'unit':value.get('unit') if isinstance(value,dict) else definition.unit, 'type':kind}
    except (ValueError, TypeError, InvalidOperation, OverflowError):
        field_error(key, f'Enter a valid {kind.replace("_"," ")} for {definition.label}')

def validate_values(db, family, values, *, axes_only=False):
    known = {x.spec_key:x for x in definitions(db, family)}
    result = {}
    for key, raw in values.items():
        if key not in known: field_error(key, f'{key.replace("_"," ")} is not configured for this family', 'UNKNOWN_SPECIFICATION')
        if axes_only and not known[key].variation_axis: field_error(key, f'{known[key].label} is not a permitted variation axis')
        result[key] = normalize_value(known[key], raw)
    return result

def save_model_values(db, model, values):
    normalized = validate_values(db, model.family, values)
    known = {x.spec_key:x for x in definitions(db, model.family)}
    for key, data in normalized.items():
        row = db.scalar(select(m.ProductModelValue).where(m.ProductModelValue.product_model_id==model.id,
            m.ProductModelValue.definition_id==known[key].id))
        if row: row.value = data
        else: db.add(m.ProductModelValue(product_model_id=model.id, definition_id=known[key].id, value=data))
    db.flush()
    db.expire(model, ['values'])

def save_variant_values(db,variant,values):
    if not variant.family: return
    known={x.spec_key:x for x in definitions(db,variant.family)}
    for key,raw in values.items():
        if key not in known: continue
        d=known[key];value=normalize_value(d,raw)
        row=db.scalar(select(m.ProductSpecValue).where(m.ProductSpecValue.product_id==variant.id,m.ProductSpecValue.definition_id==d.id))
        if row: row.value=value
        else: db.add(m.ProductSpecValue(product_id=variant.id,definition_id=d.id,value=value))

def get_effective_specs(db, variant, visibility=None, *, definition_rows=None, variant_values=None):
    family = variant.family
    if not family:
        return [{'attribute_id':None,'code':key,'name':key.replace('_',' ').title(),'group':'GENERAL',
            'value':value,'unit':None,'source':'VARIANT','sort_order':i} for i,(key,value) in enumerate((variant.specs or {}).items()) if value not in (None,'',[])]
    defs = definition_rows if definition_rows is not None else definitions(db, family)
    model_values = {x.definition_id:x.value for x in variant.product_model.values} if variant.product_model else {}
    values = variant_values if variant_values is not None else {x.definition_id:x.value for x in db.scalars(select(m.ProductSpecValue).where(m.ProductSpecValue.product_id==variant.id))}
    result = []
    for d in defs:
        if visibility and not getattr(d, visibility, False): continue
        default = d.default_value
        raw = default.get('value') if isinstance(default,dict) and 'value' in default else default
        source = 'FAMILY_DEFAULT'
        if model_values.get(d.id,{}).get('value') not in (None,'',[]): raw=model_values[d.id]['value']; source='MODEL'
        legacy_values={canonical_code(k):v for k,v in (variant.specs or {}).items()}
        variant_value=(variant.specs or {}).get(d.spec_key,legacy_values.get(canonical_code(d.spec_key)))
        if variant_value not in (None,'',[]): raw=variant_value; source='VARIANT'
        if values.get(d.id,{}).get('value') not in (None,'',[]): raw=values[d.id]['value']; source='VARIANT'
        if raw in (None,'',[]): continue
        result.append({'attribute_id':d.attribute_id or d.id,'definition_id':d.id,'code':d.spec_key,'name':d.label,
            'group':d.group_name,'value':raw,'unit':raw.get('unit') if isinstance(raw,dict) else d.unit,
            'source':source,'sort_order':d.sort_order,'filterable':d.filterable,'searchable':d.searchable})
    known = {d.spec_key for d in defs}
    # Preserve provenance and legacy properties, never silently remove historical fields.
    if not visibility or not defs:
        for key,value in (variant.specs or {}).items():
            if key not in known and value not in (None,'',[]):
                result.append({'attribute_id':None,'code':key,'name':key.replace('_',' ').title(),'group':'GENERAL',
                    'value':value,'unit':None,'source':'VARIANT','sort_order':999})
    return result

def effective_media(variant):
    if getattr(variant,'_catalogue_snapshot',None): return variant.media
    available=lambda rows:[x for x in rows if x.archived_at is None and x.upload_status=='READY']
    exact=available(variant.media or [])
    common=available(variant.product_model.media or []) if variant.product_model else []
    family=available([x for x in variant.family.media if not x.product_id and not x.product_model_id]) if variant.family else []
    def kind(media):
        return 'image' if media.media_type=='image' or (media.media_type or '').startswith('image/') else 'document:'+str(media.document_type or 'Other')
    # Inherit independently by attachment class: a SKU datasheet must not hide its model image.
    kinds={kind(x) for x in [*exact,*common,*family]}
    resolved=[]
    for key in sorted(kinds):
        resolved.extend(next((matches for rows in (exact,common,family) if (matches:=[x for x in rows if kind(x)==key])),[]))
    return sorted(resolved,key=lambda x:(x.media_type!='image',not x.is_primary,x.sort_order,x.id))

def signature(values):
    canonical={}
    for key,value in values.items():
        raw=value.get('value') if isinstance(value,dict) and 'type' in value else value
        if isinstance(raw,dict) and 'amount' in raw:
            raw={'amount':format(Decimal(str(raw['amount'])).normalize(),'f'),'unit':raw['unit']}
        elif isinstance(raw,(int,float,Decimal)): raw=format(Decimal(str(raw)).normalize(),'f')
        canonical[key]=raw
    return hashlib.sha256(json.dumps(canonical,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

def sku_for(model, values):
    codes={'MODEL':model.model_number}
    for key,value in values.items():
        raw=value.get('value') if isinstance(value,dict) and 'type' in value else value
        text=(raw['amount']+raw['unit']) if isinstance(raw,dict) else str(raw)
        text={'White':'WH','Black':'BK'}.get(text,text)
        codes[key.upper()]=re.sub(r'[^A-Za-z0-9.-]','',text)
        if key=='body_color': codes['COLOR']=codes[key.upper()]
    template=model.sku_template or '{MODEL}'
    try: value=template.format_map(codes)
    except (KeyError,ValueError): field_error('sku_template','SKU template uses an unavailable variation attribute')
    if not value or len(value)>80: field_error('sku_template','Generated SKU must contain 1–80 characters')
    return value

def preview_variants(db, model, axes):
    known={x.spec_key:x for x in definitions(db,model.family)}
    if set(axes)!=set(model.variation_axes or []): field_error('axes','Choose values for every configured variation axis')
    if any(not isinstance(v,list) or not v for v in axes.values()): field_error('axes','Every variation axis needs at least one value')
    count=math.prod(len(v) for v in axes.values())
    if count>500: field_error('axes','Generate at most 500 combinations at a time')
    normalized={key:[validate_values(db,model.family,{key:v},axes_only=True)[key] for v in values] for key,values in axes.items()}
    rows=[]; seen=set()
    for combo in itertools.product(*normalized.values()):
        values=dict(zip(normalized,combo)); sig=signature(values)
        if sig in seen: continue
        seen.add(sig)
        rows.append({'signature':sig,'sku':sku_for(model,values),'specs':{k:v['value'] for k,v in values.items()}})
    existing=set(db.scalars(select(m.Product.variation_signature).where(m.Product.product_model_id==model.id)))
    for row in rows: row['exists']=row['signature'] in existing
    return rows

def attach_legacy_model(db, product):
    if product.product_model_id or not product.family_id: return
    # One model per old SKU avoids guessing unsafe grouping or changing old references.
    number=(product.model_number or product.sku)[:100]
    if db.scalar(select(m.ProductModel.id).where(m.ProductModel.workspace==product.workspace,m.ProductModel.model_number==number)):
        number=f'{number[:62]}-{product.id}'
    row=m.ProductModel(workspace=product.workspace,family_id=product.family_id,name=product.name,
        model_number=number,brand=product.brand,manufacturer=product.manufacturer,description=product.description,
        status=product.status,warranty=product.warranty,lead_time_days=product.lead_time_days,
        tax_rate=product.tax_rate,minimum_order_quantity=product.minimum_order_quantity,variation_axes=[])
    db.add(row);db.flush();product.product_model_id=row.id

def assert_publishable(db, model):
    active=[x for x in model.variants if x.status!='ARCHIVED']
    if not active: field_error('variants','Add at least one sellable variant before publishing')
    missing=[]
    for variant in active:
        resolved={x['code'] for x in get_effective_specs(db,variant)}
        missing += [f'{variant.sku}: {d.label}' for d in definitions(db,model.family) if d.required and d.spec_key not in resolved]
    if missing: field_error('status','Complete required specifications: '+', '.join(missing))

def display_value(row):
    raw=row['value'];unit=row.get('unit')
    if isinstance(raw,dict): return f"{raw.get('amount',raw.get('value',''))} {raw.get('unit','')}".strip()
    if isinstance(raw,list): return ' / '.join(map(str,raw))
    if isinstance(raw,bool): return 'Yes' if raw else 'No'
    return f'{raw} {unit}'.strip() if unit else str(raw)

def catalogue_snapshot(db,product):
    return {'name':product.name,'model_number':product.product_model.model_number if product.product_model else product.model_number,
        'family_name':product.family.name if product.family else product.name,'sku':product.sku,'unit':product.unit,
        'warranty':product.warranty or (product.product_model.warranty if product.product_model else None),
        'description':product.description or (product.product_model.description if product.product_model else None),
        'effective_specs':get_effective_specs(db,product,'show_in_quotation_pdf'),
        'media_ids':[x.id for x in effective_media(product) if x.media_type=='image' or x.media_type.startswith('image/')]}

def snapshot_product(db,product,snapshot):
    if not snapshot: return product
    from types import SimpleNamespace
    data={c.name:getattr(product,c.name) for c in m.Product.__table__.columns}
    for key in ['name','model_number','sku','unit','warranty','description']:
        if key in snapshot: data[key]=snapshot[key]
    data['specs']={x['code']:x['value'] for x in snapshot.get('effective_specs',[])}
    data['category']=product.category
    data['family']=SimpleNamespace(name=snapshot.get('family_name',product.name),media=[],features=[],applications=[],suitability_guidance=None)
    data['product_model']=None
    data['available']=product.available
    data['media']=[row for mid in snapshot.get('media_ids',[]) if (row:=db.get(m.ProductMedia,mid))]
    data['_catalogue_snapshot']=snapshot;data['_catalogue_db']=db
    return SimpleNamespace(**data)
