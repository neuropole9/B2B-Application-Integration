create extension if not exists "pgcrypto";

create type public.member_role as enum ('admin', 'staff');
create type public.quote_status as enum ('draft', 'issued', 'archived');

create table public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  legal_name text not null,
  settings jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table public.memberships (
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role public.member_role not null default 'staff',
  created_at timestamptz not null default now(),
  primary key (organization_id, user_id)
);

create table public.customers (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  company_name text not null,
  contact_person text not null default '',
  address text not null default '',
  email text not null default '',
  phone text not null default '',
  gstin text,
  archived boolean not null default false,
  updated_at timestamptz not null default now()
);

create table public.quotations (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  customer_id uuid references public.customers(id),
  status public.quote_status not null default 'draft',
  quote_number text not null,
  revision integer not null default 0,
  parent_quote_id uuid references public.quotations(id),
  quote_date date not null,
  metadata jsonb not null default '{}'::jsonb,
  equipment jsonb not null default '{}'::jsonb,
  columns jsonb not null default '[]'::jsonb,
  rows jsonb not null default '[]'::jsonb,
  financial_config jsonb not null default '{}'::jsonb,
  sections jsonb not null default '[]'::jsonb,
  technical_specs jsonb not null default '[]'::jsonb,
  product_images jsonb not null default '[]'::jsonb,
  customer_snapshot jsonb,
  company_snapshot jsonb,
  issued_totals jsonb,
  version integer not null default 1,
  created_by uuid references auth.users(id),
  updated_at timestamptz not null default now(),
  issued_at timestamptz,
  unique (organization_id, quote_number, revision),
  check (jsonb_array_length(rows) <= 10),
  check (jsonb_array_length(columns) <= 8),
  check (revision >= 0)
);

create table public.issued_documents (
  id uuid primary key default gen_random_uuid(),
  quotation_id uuid not null references public.quotations(id) on delete restrict,
  organization_id uuid not null references public.organizations(id) on delete cascade,
  storage_path text not null,
  sha256 text,
  created_at timestamptz not null default now(),
  unique (quotation_id)
);

create table public.audit_events (
  id bigserial primary key,
  organization_id uuid not null references public.organizations(id) on delete cascade,
  actor_id uuid references auth.users(id),
  event_type text not null,
  target_table text not null,
  target_id uuid not null,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create or replace function public.is_member(org uuid)
returns boolean
language sql
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.memberships
    where organization_id = org and user_id = auth.uid()
  );
$$;

create or replace function public.is_admin(org uuid)
returns boolean
language sql
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.memberships
    where organization_id = org and user_id = auth.uid() and role = 'admin'
  );
$$;

create or replace function public.prevent_issued_mutation()
returns trigger
language plpgsql
as $$
begin
  if old.status = 'issued' and new is distinct from old then
    raise exception 'issued quotations are immutable; create a revision';
  end if;
  return new;
end;
$$;

create trigger quotations_issued_immutable
before update on public.quotations
for each row execute function public.prevent_issued_mutation();

alter table public.organizations enable row level security;
alter table public.memberships enable row level security;
alter table public.customers enable row level security;
alter table public.quotations enable row level security;
alter table public.issued_documents enable row level security;
alter table public.audit_events enable row level security;

create policy "members read organizations" on public.organizations for select using (public.is_member(id));
create policy "admins update organizations" on public.organizations for update using (public.is_admin(id));

create policy "members read memberships" on public.memberships for select using (public.is_member(organization_id));
create policy "admins manage memberships" on public.memberships for all using (public.is_admin(organization_id)) with check (public.is_admin(organization_id));

create policy "members read customers" on public.customers for select using (public.is_member(organization_id));
create policy "members write customers" on public.customers for insert with check (public.is_member(organization_id));
create policy "members update customers" on public.customers for update using (public.is_member(organization_id)) with check (public.is_member(organization_id));

create policy "members read quotations" on public.quotations for select using (public.is_member(organization_id));
create policy "members insert quotations" on public.quotations for insert with check (public.is_member(organization_id));
create policy "members update draft quotations" on public.quotations for update using (public.is_member(organization_id) and status <> 'issued') with check (public.is_member(organization_id));

create policy "members read issued documents" on public.issued_documents for select using (public.is_member(organization_id));
create policy "members read audit events" on public.audit_events for select using (public.is_member(organization_id));

insert into storage.buckets (id, name, public)
values ('quote-assets', 'quote-assets', false), ('issued-pdfs', 'issued-pdfs', false)
on conflict (id) do nothing;

create policy "members read private quote assets"
on storage.objects for select
using (bucket_id in ('quote-assets', 'issued-pdfs') and public.is_member((storage.foldername(name))[1]::uuid));

create policy "members upload quote assets"
on storage.objects for insert
with check (bucket_id = 'quote-assets' and public.is_member((storage.foldername(name))[1]::uuid));
