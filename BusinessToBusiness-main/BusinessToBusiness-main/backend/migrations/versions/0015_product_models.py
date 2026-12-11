"""Add model hierarchy without rewriting sellable SKU identities or history.

Revision ID: 0015; Revises: 0014
"""
from alembic import op
import sqlalchemy as sa
import uuid
import re

revision='0015'
down_revision='0014'
branch_labels=None
depends_on=None

def upgrade():
    bind=op.get_bind()
    if 'product_models' not in sa.inspect(bind).get_table_names():
        with op.batch_alter_table('product_families') as batch:
            batch.create_unique_constraint('uq_product_families_id_workspace',['id','workspace'])
        op.create_table('catalogue_attributes',
            sa.Column('id',sa.String(36),primary_key=True),sa.Column('code',sa.String(80),nullable=False,unique=True,index=True),
            sa.Column('name',sa.String(120),nullable=False),sa.Column('data_type',sa.String(30),nullable=False),
            sa.Column('description',sa.String(500)),sa.Column('group_name',sa.String(40),nullable=False,server_default='GENERAL'),
            sa.Column('default_unit',sa.String(40)),sa.Column('allowed_units',sa.JSON(),nullable=False),
            sa.Column('allowed_options',sa.JSON(),nullable=False),sa.Column('searchable',sa.Boolean(),nullable=False),
            sa.Column('filterable',sa.Boolean(),nullable=False),sa.Column('comparable',sa.Boolean(),nullable=False),
            sa.Column('status',sa.String(32),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
        op.create_table('product_models',
            sa.Column('id',sa.String(36),primary_key=True),sa.Column('workspace',sa.String(32),nullable=False,index=True),
            sa.Column('family_id',sa.String(36),sa.ForeignKey('product_families.id'),nullable=False,index=True),
            sa.Column('name',sa.String(180),nullable=False,index=True),sa.Column('model_number',sa.String(100),nullable=False,index=True),
            sa.Column('internal_name',sa.String(180)),sa.Column('brand',sa.String(100),nullable=False),sa.Column('manufacturer',sa.String(120)),
            sa.Column('description',sa.Text()),sa.Column('short_description',sa.String(500)),
            sa.Column('status',sa.String(32),nullable=False,index=True),sa.Column('warranty',sa.String(120)),sa.Column('lead_time_days',sa.Integer()),
            sa.Column('minimum_order_quantity',sa.Numeric(14,2),nullable=False),sa.Column('tax_rate',sa.Numeric(6,2),nullable=False),
            sa.Column('sku_template',sa.String(255),nullable=False),sa.Column('variation_axes',sa.JSON(),nullable=False),
            sa.Column('sort_order',sa.Integer(),nullable=False),sa.Column('created_by',sa.String(36),sa.ForeignKey('users.id')),
            sa.Column('updated_by',sa.String(36),sa.ForeignKey('users.id')),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),
            sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False),
            sa.UniqueConstraint('workspace','model_number',name='uq_product_model_number'),
            sa.UniqueConstraint('id','workspace','family_id',name='uq_product_model_scope'),
            sa.ForeignKeyConstraint(['family_id','workspace'],['product_families.id','product_families.workspace'],name='fk_product_model_family_scope'),
            sa.CheckConstraint("workspace IN ('LIGHTING','AUTOMATION')",name='ck_product_models_application'))
        with op.batch_alter_table('products') as batch:
            batch.add_column(sa.Column('product_model_id',sa.String(36),nullable=True))
            batch.add_column(sa.Column('variation_signature',sa.String(64),nullable=True))
            batch.create_foreign_key('fk_products_model','product_models',['product_model_id'],['id'])
            batch.create_index('ix_products_product_model_id',['product_model_id'])
            batch.create_unique_constraint('uq_model_variation_signature',['product_model_id','variation_signature'])
            batch.create_check_constraint('ck_product_model_requires_family','product_model_id IS NULL OR family_id IS NOT NULL')
            batch.create_foreign_key('fk_product_variant_model_scope','product_models',['product_model_id','workspace','family_id'],['id','workspace','family_id'])
        with op.batch_alter_table('product_media') as batch:
            batch.add_column(sa.Column('product_model_id',sa.String(36),nullable=True))
            batch.add_column(sa.Column('document_type',sa.String(32),nullable=True))
            batch.add_column(sa.Column('source_media_id',sa.String(36),nullable=True))
            batch.create_foreign_key('fk_product_media_source','product_media',['source_media_id'],['id'])
            batch.create_foreign_key('fk_product_media_model','product_models',['product_model_id'],['id'])
            batch.create_index('ix_product_media_product_model_id',['product_model_id'])
        with op.batch_alter_table('product_spec_definitions') as batch:
            batch.add_column(sa.Column('attribute_id',sa.String(36),nullable=True))
            batch.add_column(sa.Column('group_name',sa.String(40),nullable=False,server_default='GENERAL'))
            for name in ['filterable','comparable','variation_axis']:
                batch.add_column(sa.Column(name,sa.Boolean(),nullable=False,server_default=sa.false()))
            batch.add_column(sa.Column('show_in_technical_pdf',sa.Boolean(),nullable=False,server_default=sa.true()))
            batch.create_foreign_key('fk_spec_attribute','catalogue_attributes',['attribute_id'],['id'])
            batch.create_index('ix_product_spec_definitions_attribute_id',['attribute_id'])
        op.create_table('product_model_values',sa.Column('id',sa.String(36),primary_key=True),
            sa.Column('product_model_id',sa.String(36),sa.ForeignKey('product_models.id'),nullable=False,index=True),
            sa.Column('definition_id',sa.String(36),sa.ForeignKey('product_spec_definitions.id'),nullable=False,index=True),
            sa.Column('value',sa.JSON(),nullable=False),sa.UniqueConstraint('product_model_id','definition_id',name='uq_product_model_value'))
    meta=sa.MetaData()
    if 'catalogue_snapshot' not in {c['name'] for c in sa.inspect(bind).get_columns('quotation_items')}:
        with op.batch_alter_table('quotation_items') as batch:
            batch.add_column(sa.Column('catalogue_snapshot',sa.JSON(),nullable=False,server_default='{}'))
    products=sa.Table('products',meta,autoload_with=bind); models=sa.Table('product_models',meta,autoload_with=bind)
    families=sa.Table('product_families',meta,autoload_with=bind)
    # Legacy products without a family get a dedicated deterministic family, keeping classification intact.
    for row in bind.execute(sa.select(products).where(products.c.product_model_id.is_(None))).mappings().all():
        family_id=row['family_id']
        if not family_id:
            family_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'alphanumeric-family:'+row['id']))
            bind.execute(families.insert().values(id=family_id,workspace=row['workspace'],category_id=row['category_id'],
                name=row['name'],slug='legacy-'+row['id'],brand=row['brand'],features=[],applications=[],status=row['status'],
                created_at=row['created_at'],updated_at=row['updated_at']))
        model_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'alphanumeric-model:'+row['id']))
        number=(row['model_number'] or row['sku'])[:100]
        if bind.scalar(sa.select(models.c.id).where(models.c.workspace==row['workspace'],models.c.model_number==number)):
            number=number[:62]+'-'+row['id']
        bind.execute(models.insert().values(id=model_id,workspace=row['workspace'],family_id=family_id,name=row['name'],
            model_number=number,brand=row['brand'],manufacturer=row['manufacturer'],description=row['description'],
            internal_name=row['internal_name'],status=row['status'],warranty=row['warranty'],lead_time_days=row['lead_time_days'],
            minimum_order_quantity=row['minimum_order_quantity'],tax_rate=row['tax_rate'],sku_template='{MODEL}',variation_axes=[],
            sort_order=0,created_at=row['created_at'],updated_at=row['updated_at']))
        bind.execute(products.update().where(products.c.id==row['id']).values(product_model_id=model_id,family_id=family_id))
    defs=sa.Table('product_spec_definitions',meta,autoload_with=bind); attrs=sa.Table('catalogue_attributes',meta,autoload_with=bind)
    aliases={'watt':'wattage','watts':'wattage','power_wattage':'wattage','color_temperature':'cct','colour_temperature':'cct','body_colour':'body_color'}
    for row in bind.execute(sa.select(defs)).mappings().all():
        code=re.sub(r'[^a-z0-9]+','_',row['spec_key'].lower()).strip('_');code=aliases.get(code,code)
        # Incompatible legacy definitions stay distinct rather than converting values destructively.
        attribute=bind.execute(sa.select(attrs).where(attrs.c.code==code)).mappings().first()
        if attribute and attribute['data_type']!=row['data_type']: code=code+'_'+row['data_type'];attribute=None
        if not attribute:
            attribute=bind.execute(sa.select(attrs).where(attrs.c.code==code)).mappings().first()
        aid=attribute['id'] if attribute else str(uuid.uuid5(uuid.NAMESPACE_URL,'alphanumeric-attribute:'+code))
        if not attribute:
            from datetime import datetime, timezone
            bind.execute(attrs.insert().values(id=aid,code=code,name=row['label'],data_type=row['data_type'],description=row['help_text'],
                group_name='GENERAL',default_unit=row['unit'],allowed_units=row['allowed_units'] or [],allowed_options=row['allowed_values'] or [],
                searchable=row['searchable'],filterable=False,comparable=False,status='ACTIVE',created_at=datetime.now(timezone.utc)))
        bind.execute(defs.update().where(defs.c.id==row['id']).values(attribute_id=aid))
    quotes=sa.Table('quotation_items',meta,autoload_with=bind)
    media=sa.Table('product_media',meta,autoload_with=bind)
    spec_values=sa.Table('product_spec_values',meta,autoload_with=bind)
    for item in bind.execute(sa.select(quotes)).mappings().all():
        if item['catalogue_snapshot']: continue
        product=bind.execute(sa.select(products).where(products.c.id==item['product_id'])).mappings().first()
        if not product: continue
        family=bind.execute(sa.select(families).where(families.c.id==product['family_id'])).mappings().first()
        fields=bind.execute(sa.select(defs).where(defs.c.category_id==product['category_id'],defs.c.workspace==product['workspace'],
            defs.c.status=='ACTIVE',sa.or_(defs.c.product_family_id==product['family_id'],defs.c.product_family_id.is_(None))).order_by(defs.c.sort_order)).mappings().all()
        stored={v['definition_id']:v['value'] for v in bind.execute(sa.select(spec_values).where(spec_values.c.product_id==product['id'])).mappings()}
        specs=[]
        for d in fields:
            if not d['show_in_project_book']: continue
            raw=stored.get(d['id'],{}).get('value',(product['specs'] or {}).get(d['spec_key']))
            if raw in (None,'',[]): continue
            specs.append({'code':d['spec_key'],'name':d['label'],'value':raw,'unit':d['unit'],'group':'GENERAL','sort_order':d['sort_order'],'source':'VARIANT'})
        if not fields:
            specs=[{'code':key,'name':key.replace('_',' ').title(),'value':value,'unit':None,'group':'GENERAL','sort_order':i,'source':'VARIANT'}
                for i,(key,value) in enumerate((product['specs'] or {}).items()) if value not in (None,'',[])]
        image_query=sa.select(media).where(media.c.archived_at.is_(None),media.c.upload_status=='READY').order_by(media.c.is_primary.desc(),media.c.sort_order,media.c.id)
        images=bind.execute(image_query.where(media.c.product_id==product['id'])).mappings().all()
        if not images: images=bind.execute(image_query.where(media.c.product_family_id==product['family_id'],media.c.product_id.is_(None),media.c.product_model_id.is_(None))).mappings().all()
        snapshot={'name':item['description'],'sku':item['sku'],'model_number':product['model_number'],'family_name':family['name'] if family else product['name'],
            'unit':product['unit'],'warranty':product['warranty'],'description':product['description'],'effective_specs':specs,
            'media_ids':[x['id'] for x in images if x['media_type']=='image' or x['media_type'].startswith('image/')]}
        bind.execute(quotes.update().where(quotes.c.id==item['id']).values(catalogue_snapshot=snapshot))

def downgrade():
    # Shared values/media must be flattened before dropping the hierarchy. Refuse lossy rollback.
    bind=op.get_bind()
    # Snapshot retention is deliberately not undone; restoring a backup is the lossless rollback.
    if bind.scalar(sa.text('SELECT COUNT(*) FROM product_model_values')) or bind.scalar(sa.text('SELECT COUNT(*) FROM product_media WHERE product_model_id IS NOT NULL')) or bind.scalar(sa.text('SELECT COUNT(*) FROM product_models WHERE created_by IS NOT NULL')):
        raise RuntimeError('Export/flatten model values and media before downgrade; restore the pre-upgrade backup for a lossless rollback')
    op.drop_table('product_model_values')
    with op.batch_alter_table('product_spec_definitions') as batch:
        batch.drop_constraint('fk_spec_attribute',type_='foreignkey');batch.drop_index('ix_product_spec_definitions_attribute_id')
        for col in ['attribute_id','group_name','filterable','comparable','variation_axis','show_in_technical_pdf']: batch.drop_column(col)
    with op.batch_alter_table('product_media') as batch:
        batch.drop_constraint('fk_product_media_source',type_='foreignkey');batch.drop_column('source_media_id')
        batch.drop_constraint('fk_product_media_model',type_='foreignkey');batch.drop_index('ix_product_media_product_model_id')
        batch.drop_column('product_model_id');batch.drop_column('document_type')
    with op.batch_alter_table('products') as batch:
        batch.drop_constraint('fk_product_variant_model_scope',type_='foreignkey');batch.drop_constraint('ck_product_model_requires_family',type_='check')
        batch.drop_constraint('fk_products_model',type_='foreignkey');batch.drop_constraint('uq_model_variation_signature',type_='unique')
        batch.drop_index('ix_products_product_model_id');batch.drop_column('product_model_id');batch.drop_column('variation_signature')
    op.drop_table('product_models');op.drop_table('catalogue_attributes')
    with op.batch_alter_table('product_families') as batch: batch.drop_constraint('uq_product_families_id_workspace',type_='unique')
