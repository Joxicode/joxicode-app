-- JOXICODE TECHNOLOGIES DATABASE
-- Run this entire script in Supabase SQL Editor.
-- Authentication passwords are managed by Supabase Auth, NEVER stored in profiles.

create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  username text unique not null,
  full_name text default '',
  role text not null default 'user' check (role in ('user','admin')),
  created_at timestamptz not null default now()
);

create table if not exists public.lessons (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  description text not null default '',
  price numeric(12,2) not null default 0,
  category text default '',
  level text default 'All levels',
  created_by uuid references auth.users(id),
  created_at timestamptz not null default now()
);

create table if not exists public.ebooks (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  description text not null default '',
  price numeric(12,2) not null default 0,
  category text default 'Ebook',
  file_url text,
  created_by uuid references auth.users(id),
  created_at timestamptz not null default now()
);

create table if not exists public.project_requests (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  project_type text not null,
  budget text,
  timeline text,
  details text not null,
  status text not null default 'submitted',
  admin_notes text,
  created_at timestamptz not null default now()
);

create table if not exists public.payment_submissions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  amount numeric(12,2) not null check (amount > 0),
  purpose text not null,
  reference text not null,
  note text default '',
  status text not null default 'pending' check (status in ('pending','verified','rejected')),
  reviewed_by uuid references auth.users(id),
  reviewed_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.notifications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  message text not null,
  is_read boolean not null default false,
  created_at timestamptz not null default now()
);

create table if not exists public.support_tickets (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject text not null,
  message text not null,
  status text not null default 'open' check (status in ('open','in_progress','resolved','closed')),
  admin_reply text,
  created_at timestamptz not null default now()
);

-- Create profile automatically on Supabase Auth signup.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  desired_username text;
begin
  desired_username := coalesce(
    nullif(new.raw_user_meta_data->>'username',''),
    split_part(new.email,'@',1) || '_' || substr(new.id::text,1,6)
  );
  insert into public.profiles(id, username, full_name)
  values (
    new.id,
    desired_username,
    coalesce(new.raw_user_meta_data->>'full_name','')
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row execute procedure public.handle_new_user();

-- Security helper: checks the role in the protected profile table.
create or replace function public.is_joxicode_admin()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.profiles
    where id = auth.uid() and role = 'admin'
  );
$$;

alter table public.profiles enable row level security;
alter table public.lessons enable row level security;
alter table public.ebooks enable row level security;
alter table public.project_requests enable row level security;
alter table public.payment_submissions enable row level security;
alter table public.notifications enable row level security;
alter table public.support_tickets enable row level security;

-- Profiles: users can see/update their own basic profile; admins can read all.
drop policy if exists "profile read own or admin" on public.profiles;
create policy "profile read own or admin" on public.profiles
for select to authenticated using (id = auth.uid() or public.is_joxicode_admin());

drop policy if exists "profile update own" on public.profiles;
create policy "profile update own" on public.profiles
for update to authenticated using (id = auth.uid()) with check (id = auth.uid() and role = 'user');

drop policy if exists "admin profile update" on public.profiles;
create policy "admin profile update" on public.profiles
for update to authenticated using (public.is_joxicode_admin()) with check (public.is_joxicode_admin());

-- Published catalogue is readable by authenticated users; only admins write.
drop policy if exists "authenticated read lessons" on public.lessons;
create policy "authenticated read lessons" on public.lessons
for select to authenticated using (true);
drop policy if exists "admin manage lessons" on public.lessons;
create policy "admin manage lessons" on public.lessons
for all to authenticated using (public.is_joxicode_admin()) with check (public.is_joxicode_admin());

drop policy if exists "authenticated read ebooks" on public.ebooks;
create policy "authenticated read ebooks" on public.ebooks
for select to authenticated using (true);
drop policy if exists "admin manage ebooks" on public.ebooks;
create policy "admin manage ebooks" on public.ebooks
for all to authenticated using (public.is_joxicode_admin()) with check (public.is_joxicode_admin());

-- Customers can create/read their own requests; admins can manage all.
drop policy if exists "project requests own or admin" on public.project_requests;
create policy "project requests own or admin" on public.project_requests
for select to authenticated using (user_id = auth.uid() or public.is_joxicode_admin());
drop policy if exists "create own project request" on public.project_requests;
create policy "create own project request" on public.project_requests
for insert to authenticated with check (user_id = auth.uid());
drop policy if exists "admin manage project requests" on public.project_requests;
create policy "admin manage project requests" on public.project_requests
for update to authenticated using (public.is_joxicode_admin()) with check (public.is_joxicode_admin());

drop policy if exists "payments own or admin read" on public.payment_submissions;
create policy "payments own or admin read" on public.payment_submissions
for select to authenticated using (user_id = auth.uid() or public.is_joxicode_admin());
drop policy if exists "submit own payment" on public.payment_submissions;
create policy "submit own payment" on public.payment_submissions
for insert to authenticated with check (user_id = auth.uid() and status = 'pending');
drop policy if exists "admin review payments" on public.payment_submissions;
create policy "admin review payments" on public.payment_submissions
for update to authenticated using (public.is_joxicode_admin()) with check (public.is_joxicode_admin());

drop policy if exists "notifications own or admin" on public.notifications;
create policy "notifications own or admin" on public.notifications
for select to authenticated using (user_id = auth.uid() or public.is_joxicode_admin());
drop policy if exists "admin create notifications" on public.notifications;
create policy "admin create notifications" on public.notifications
for insert to authenticated with check (public.is_joxicode_admin());
drop policy if exists "user mark own notifications read" on public.notifications;
create policy "user mark own notifications read" on public.notifications
for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists "support own or admin read" on public.support_tickets;
create policy "support own or admin read" on public.support_tickets
for select to authenticated using (user_id = auth.uid() or public.is_joxicode_admin());
drop policy if exists "create own support ticket" on public.support_tickets;
create policy "create own support ticket" on public.support_tickets
for insert to authenticated with check (user_id = auth.uid());
drop policy if exists "admin manage support" on public.support_tickets;
create policy "admin manage support" on public.support_tickets
for update to authenticated using (public.is_joxicode_admin()) with check (public.is_joxicode_admin());

-- Required grants for the Supabase client API.
grant usage on schema public to authenticated;
grant select, insert, update, delete on public.profiles, public.lessons, public.ebooks,
  public.project_requests, public.payment_submissions, public.notifications, public.support_tickets
to authenticated;

-- ADMIN SETUP:
-- 1) First create a normal account through the app signup screen using your admin email.
-- 2) Find that account's UUID in Authentication > Users.
-- 3) Replace the UUID below and run this statement once:
-- update public.profiles set role = 'admin' where id = 'YOUR-AUTH-USER-UUID';
-- 4) Sign out and sign in again. The app reads role from profiles.
-- Do NOT insert a password into SQL. Admin password is the password set in Supabase Auth.
