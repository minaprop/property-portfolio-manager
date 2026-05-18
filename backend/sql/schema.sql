create extension if not exists pgcrypto;

create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  email text unique not null,
  password_hash text not null,
  created_at timestamptz not null default now()
);

create table if not exists workspaces (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  created_at timestamptz not null default now()
);

create table if not exists workspace_members (
  workspace_id uuid references workspaces(id) on delete cascade,
  user_id uuid references users(id) on delete cascade,
  role text not null default 'admin',
  primary key (workspace_id, user_id)
);

create table if not exists properties (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid references workspaces(id) on delete cascade,
  name text not null,
  address text,
  created_at timestamptz not null default now()
);

create table if not exists property_units (
  id uuid primary key default gen_random_uuid(),
  property_id uuid not null references properties(id) on delete cascade,
  unit_label text not null,
  created_at timestamptz not null default now(),
  unique(property_id, unit_label)
);

create table if not exists qbo_connections (
  workspace_id uuid primary key references workspaces(id) on delete cascade,
  realm_id text not null,
  refresh_token_encrypted text not null,
  token_updated_at timestamptz not null default now(),
  connected_by_user_id uuid references users(id)
);

create table if not exists qbo_property_map (
  property_id uuid primary key references properties(id) on delete cascade,
  qbo_location_id text not null,
  qbo_bank_account_id text not null,
  qbo_unit_account_suffix text not null,
  updated_at timestamptz not null default now()
);

create table if not exists workspace_settings (
  workspace_id uuid not null references workspaces(id) on delete cascade,
  key text not null,
  value text not null,
  updated_at timestamptz not null default now(),
  primary key (workspace_id, key)
);

create table if not exists qbo_unit_income_map (
  workspace_id uuid not null references workspaces(id) on delete cascade,
  property_id uuid not null references properties(id) on delete cascade,
  unit_label text not null,
  qbo_income_account_id text not null,
  updated_at timestamptz not null default now(),
  primary key (workspace_id, property_id, unit_label)
);

create table if not exists idempotency_keys (
  workspace_id uuid references workspaces(id) on delete cascade,
  idempotency_key text not null,
  qbo_entity text not null,
  qbo_entity_id text not null,
  created_at timestamptz not null default now(),
  primary key (workspace_id, idempotency_key)
);

create table if not exists rent_payments (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid references workspaces(id) on delete cascade,
  property_id uuid references properties(id) on delete cascade,
  unit_label text not null,
  received_date date not null,
  amount numeric(12,2) not null,
  memo text,
  qbo_deposit_id text,
  created_by_user_id uuid references users(id),
  created_at timestamptz not null default now()
);
