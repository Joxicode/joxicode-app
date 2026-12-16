-- JOXICODE TECHNOLOGIES: ISOLATED SUPABASE SETUP
-- Safe to run inside an EXISTING Supabase project.
-- All Joxicode application tables/functions/policies use the joxicode_ prefix.
-- This script does not drop or modify other applications' tables.
--
-- AUTH SECURITY:
-- Supabase Auth owns password storage and verification. Do not store plaintext
-- passwords or manually insert password hashes into auth.users.
-- Create the first account through Supabase Auth (or the app), then promote it
-- to admin using the ADMIN SETUP section at the bottom.

create extension if not exists pgcrypto;

-- =========================================================
-- 1. TABLES
-- =========================================================

create table if not exists public.joxicode_profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    username text not null unique,
    full_name text not null default '',
    role text not null default 'user'
        check (role in ('user', 'admin')),
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.joxicode_lessons (
    id uuid primary key default gen_random_uuid(),
    title text not null,
    description text not null default '',
    price numeric(12,2) not null default 0 check (price >= 0),
    category text not null default '',
    level text not null default 'All levels',
    thumbnail_url text,
    is_published boolean not null default true,
    created_by uuid references auth.users(id) on delete set null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.joxicode_ebooks (
    id uuid primary key default gen_random_uuid(),
    title text not null,
    description text not null default '',
    price numeric(12,2) not null default 0 check (price >= 0),
    category text not null default 'Ebook',
    cover_url text,
    storage_path text,
    is_published boolean not null default true,
    created_by uuid references auth.users(id) on delete set null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.joxicode_project_requests (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    project_type text not null,
    platform text,
    budget text,
    timeline text,
    details text not null,
    status text not null default 'submitted'
        check (status in ('submitted','reviewing','quoted','approved','in_progress','completed','rejected','cancelled')),
    quoted_amount numeric(12,2),
    admin_notes text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.joxicode_payment_submissions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    amount numeric(12,2) not null check (amount > 0),
    purpose text not null,
    related_item_id uuid,
    reference text not null,
    note text not null default '',
    status text not null default 'pending'
        check (status in ('pending','verified','rejected')),
    reviewed_by uuid references auth.users(id) on delete set null,
    reviewed_at timestamptz,
    admin_note text,
    created_at timestamptz not null default now()
);

create table if not exists public.joxicode_notifications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text not null,
    message text not null,
    is_read boolean not null default false,
    created_at timestamptz not null default now()
);

create table if not exists public.joxicode_support_tickets (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    subject text not null,
    message text not null,
    status text not null default 'open'
        check (status in ('open','in_progress','resolved','closed')),
    admin_reply text,
    replied_by uuid references auth.users(id) on delete set null,
    replied_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.joxicode_enrollments (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    lesson_id uuid not null references public.joxicode_lessons(id) on delete restrict,
    payment_id uuid references public.joxicode_payment_submissions(id) on delete set null,
    status text not null default 'pending'
        check (status in ('pending','active','completed','revoked')),
    enrolled_at timestamptz not null default now(),
    unique (user_id, lesson_id)
);

create table if not exists public.joxicode_ebook_purchases (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    ebook_id uuid not null references public.joxicode_ebooks(id) on delete restrict,
    payment_id uuid references public.joxicode_payment_submissions(id) on delete set null,
    status text not null default 'pending'
        check (status in ('pending','active','refunded','revoked')),
    purchased_at timestamptz not null default now(),
    unique (user_id, ebook_id)
);

-- =========================================================
-- 2. INDEXES
-- =========================================================

create index if not exists joxicode_project_user_created_idx
    on public.joxicode_project_requests(user_id, created_at desc);
create index if not exists joxicode_payment_user_created_idx
    on public.joxicode_payment_submissions(user_id, created_at desc);
create index if not exists joxicode_payment_status_idx
    on public.joxicode_payment_submissions(status, created_at desc);
create index if not exists joxicode_notifications_user_created_idx
    on public.joxicode_notifications(user_id, created_at desc);
create index if not exists joxicode_support_user_created_idx
    on public.joxicode_support_tickets(user_id, created_at desc);
create index if not exists joxicode_lessons_published_idx
    on public.joxicode_lessons(is_published, created_at desc);
create index if not exists joxicode_ebooks_published_idx
    on public.joxicode_ebooks(is_published, created_at desc);

-- =========================================================
-- 3. PROFILE CREATION FOR NEW AUTH USERS
-- =========================================================

create or replace function public.joxicode_handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_username text;
begin
    v_username := coalesce(
        nullif(trim(new.raw_user_meta_data ->> 'username'), ''),
        split_part(coalesce(new.email, 'member'), '@', 1) || '_' || left(new.id::text, 6)
    );

    insert into public.joxicode_profiles (id, username, full_name)
    values (
        new.id,
        v_username,
        coalesce(new.raw_user_meta_data ->> 'full_name', '')
    )
    on conflict (id) do nothing;

    return new;
end;
$$;

drop trigger if exists joxicode_auth_user_created on auth.users;
create trigger joxicode_auth_user_created
after insert on auth.users
for each row execute function public.joxicode_handle_new_auth_user();

-- Backfill Joxicode profiles for Auth accounts that already exist.
-- Existing app profiles/tables are not read or changed.
insert into public.joxicode_profiles (id, username, full_name)
select
    u.id,
    coalesce(
        nullif(trim(u.raw_user_meta_data ->> 'username'), ''),
        split_part(coalesce(u.email, 'member'), '@', 1) || '_' || left(u.id::text, 6)
    ),
    coalesce(u.raw_user_meta_data ->> 'full_name', '')
from auth.users u
on conflict (id) do nothing;

-- =========================================================
-- 4. UPDATED_AT TRIGGER
-- =========================================================

create or replace function public.joxicode_set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists joxicode_profiles_updated_at on public.joxicode_profiles;
create trigger joxicode_profiles_updated_at before update on public.joxicode_profiles
for each row execute function public.joxicode_set_updated_at();

drop trigger if exists joxicode_lessons_updated_at on public.joxicode_lessons;
create trigger joxicode_lessons_updated_at before update on public.joxicode_lessons
for each row execute function public.joxicode_set_updated_at();

drop trigger if exists joxicode_ebooks_updated_at on public.joxicode_ebooks;
create trigger joxicode_ebooks_updated_at before update on public.joxicode_ebooks
for each row execute function public.joxicode_set_updated_at();

drop trigger if exists joxicode_projects_updated_at on public.joxicode_project_requests;
create trigger joxicode_projects_updated_at before update on public.joxicode_project_requests
for each row execute function public.joxicode_set_updated_at();

drop trigger if exists joxicode_support_updated_at on public.joxicode_support_tickets;
create trigger joxicode_support_updated_at before update on public.joxicode_support_tickets
for each row execute function public.joxicode_set_updated_at();

-- =========================================================
-- 5. ADMIN CHECK FUNCTION
-- =========================================================

create or replace function public.joxicode_is_admin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
    select exists (
        select 1
        from public.joxicode_profiles p
        where p.id = (select auth.uid())
          and p.role = 'admin'
          and p.is_active = true
    );
$$;

revoke all on function public.joxicode_is_admin() from public;
grant execute on function public.joxicode_is_admin() to authenticated;

-- =========================================================
-- 6. ENABLE ROW LEVEL SECURITY
-- =========================================================

alter table public.joxicode_profiles enable row level security;
alter table public.joxicode_lessons enable row level security;
alter table public.joxicode_ebooks enable row level security;
alter table public.joxicode_project_requests enable row level security;
alter table public.joxicode_payment_submissions enable row level security;
alter table public.joxicode_notifications enable row level security;
alter table public.joxicode_support_tickets enable row level security;
alter table public.joxicode_enrollments enable row level security;
alter table public.joxicode_ebook_purchases enable row level security;

-- =========================================================
-- 7. REMOVE/RECREATE ONLY JOXICODE POLICIES
-- =========================================================

drop policy if exists joxicode_profiles_select on public.joxicode_profiles;
create policy joxicode_profiles_select on public.joxicode_profiles
for select to authenticated
using (id = (select auth.uid()) or public.joxicode_is_admin());

drop policy if exists joxicode_profiles_update_self on public.joxicode_profiles;
create policy joxicode_profiles_update_self on public.joxicode_profiles
for update to authenticated
using (id = (select auth.uid()))
with check (id = (select auth.uid()) and role = 'user' and is_active = true);

drop policy if exists joxicode_profiles_admin_update on public.joxicode_profiles;
create policy joxicode_profiles_admin_update on public.joxicode_profiles
for update to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

drop policy if exists joxicode_lessons_read on public.joxicode_lessons;
create policy joxicode_lessons_read on public.joxicode_lessons
for select to authenticated
using (is_published = true or public.joxicode_is_admin());

drop policy if exists joxicode_lessons_admin_all on public.joxicode_lessons;
create policy joxicode_lessons_admin_all on public.joxicode_lessons
for all to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

drop policy if exists joxicode_ebooks_read on public.joxicode_ebooks;
create policy joxicode_ebooks_read on public.joxicode_ebooks
for select to authenticated
using (is_published = true or public.joxicode_is_admin());

drop policy if exists joxicode_ebooks_admin_all on public.joxicode_ebooks;
create policy joxicode_ebooks_admin_all on public.joxicode_ebooks
for all to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

drop policy if exists joxicode_projects_select on public.joxicode_project_requests;
create policy joxicode_projects_select on public.joxicode_project_requests
for select to authenticated
using (user_id = (select auth.uid()) or public.joxicode_is_admin());

drop policy if exists joxicode_projects_insert on public.joxicode_project_requests;
create policy joxicode_projects_insert on public.joxicode_project_requests
for insert to authenticated
with check (user_id = (select auth.uid()));

drop policy if exists joxicode_projects_admin_update on public.joxicode_project_requests;
create policy joxicode_projects_admin_update on public.joxicode_project_requests
for update to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

drop policy if exists joxicode_payments_select on public.joxicode_payment_submissions;
create policy joxicode_payments_select on public.joxicode_payment_submissions
for select to authenticated
using (user_id = (select auth.uid()) or public.joxicode_is_admin());

drop policy if exists joxicode_payments_insert on public.joxicode_payment_submissions;
create policy joxicode_payments_insert on public.joxicode_payment_submissions
for insert to authenticated
with check (user_id = (select auth.uid()) and status = 'pending');

drop policy if exists joxicode_payments_admin_update on public.joxicode_payment_submissions;
create policy joxicode_payments_admin_update on public.joxicode_payment_submissions
for update to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

drop policy if exists joxicode_notifications_select on public.joxicode_notifications;
create policy joxicode_notifications_select on public.joxicode_notifications
for select to authenticated
using (user_id = (select auth.uid()) or public.joxicode_is_admin());

drop policy if exists joxicode_notifications_admin_insert on public.joxicode_notifications;
create policy joxicode_notifications_admin_insert on public.joxicode_notifications
for insert to authenticated
with check (public.joxicode_is_admin());

drop policy if exists joxicode_notifications_update_self on public.joxicode_notifications;
create policy joxicode_notifications_update_self on public.joxicode_notifications
for update to authenticated
using (user_id = (select auth.uid()))
with check (user_id = (select auth.uid()));

drop policy if exists joxicode_support_select on public.joxicode_support_tickets;
create policy joxicode_support_select on public.joxicode_support_tickets
for select to authenticated
using (user_id = (select auth.uid()) or public.joxicode_is_admin());

drop policy if exists joxicode_support_insert on public.joxicode_support_tickets;
create policy joxicode_support_insert on public.joxicode_support_tickets
for insert to authenticated
with check (user_id = (select auth.uid()));

drop policy if exists joxicode_support_admin_update on public.joxicode_support_tickets;
create policy joxicode_support_admin_update on public.joxicode_support_tickets
for update to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

drop policy if exists joxicode_enrollments_select on public.joxicode_enrollments;
create policy joxicode_enrollments_select on public.joxicode_enrollments
for select to authenticated
using (user_id = (select auth.uid()) or public.joxicode_is_admin());

drop policy if exists joxicode_enrollments_admin_all on public.joxicode_enrollments;
create policy joxicode_enrollments_admin_all on public.joxicode_enrollments
for all to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

drop policy if exists joxicode_ebook_purchases_select on public.joxicode_ebook_purchases;
create policy joxicode_ebook_purchases_select on public.joxicode_ebook_purchases
for select to authenticated
using (user_id = (select auth.uid()) or public.joxicode_is_admin());

drop policy if exists joxicode_ebook_purchases_admin_all on public.joxicode_ebook_purchases;
create policy joxicode_ebook_purchases_admin_all on public.joxicode_ebook_purchases
for all to authenticated
using (public.joxicode_is_admin())
with check (public.joxicode_is_admin());

-- =========================================================
-- 8. API GRANTS
-- =========================================================

grant usage on schema public to authenticated;

grant select, update on public.joxicode_profiles to authenticated;
grant select, insert, update, delete on
    public.joxicode_lessons,
    public.joxicode_ebooks,
    public.joxicode_project_requests,
    public.joxicode_payment_submissions,
    public.joxicode_notifications,
    public.joxicode_support_tickets,
    public.joxicode_enrollments,
    public.joxicode_ebook_purchases
to authenticated;

-- =========================================================
-- 9. ADMIN ACCOUNT SETUP
-- =========================================================
-- IMPORTANT: SQL Editor can assign the admin role after the Auth account exists.
-- It is not a supported/safe way to create an Auth password by inserting into
-- auth.users. Create the account first using Supabase Dashboard:
-- Authentication -> Users -> Add user (or sign up once in the app).
--
-- Then run the statement below, replacing the email with the exact admin email.
-- This sets the role in Joxicode's own profile table only.

-- update public.joxicode_profiles
-- set role = 'admin', is_active = true
-- where id = (
--     select id from auth.users
--     where lower(email) = lower('admin@example.com')
--     limit 1
-- );

-- Optional: verify that the admin profile was promoted:
-- select p.id, u.email, p.username, p.full_name, p.role, p.is_active
-- from public.joxicode_profiles p
-- join auth.users u on u.id = p.id
-- where p.role = 'admin';

-- END OF JOXICODE SQL SETUP
