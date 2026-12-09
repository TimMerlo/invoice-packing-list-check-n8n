-- Invoice vs packing list check: one row per check (demo data only).
-- Run once in the Supabase SQL Editor.
create table if not exists document_checks (
  id                 bigint generated always as identity primary key,
  checked_at         timestamptz not null default now(),
  invoice_no         text,
  packing_list_ref   text,
  invoice_file       text,
  packing_list_file  text,
  status             text not null check (status in ('ok','warnings','mismatch','extraction_failed')),
  errors             integer not null default 0,
  warnings           integer not null default 0,
  issues             jsonb not null default '[]',
  extracted          jsonb
);
alter table document_checks enable row level security;   -- only the service key (n8n) can read/write
select 'document_checks ready' as result;
