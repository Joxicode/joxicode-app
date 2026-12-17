create table if not exists joxicode_orders (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  kind text not null, title text not null, price numeric default 0,
  status text not null default 'unpaid', created_at timestamptz default now());
alter table joxicode_orders enable row level security;

create or replace function joxicode_is_admin() returns boolean
language sql security definer set search_path = public as
$$ select exists(select 1 from joxicode_profiles where id = auth.uid() and role = 'admin') $$;

create policy "orders read" on joxicode_orders for select using (user_id = auth.uid() or joxicode_is_admin());
create policy "orders add" on joxicode_orders for insert with check (user_id = auth.uid() and status = 'unpaid');
create policy "orders submit" on joxicode_orders for update using (user_id = auth.uid() and status = 'unpaid')
  with check (user_id = auth.uid() and status = 'submitted');
create policy "orders admin" on joxicode_orders for update using (joxicode_is_admin());

alter table joxicode_payment_submissions add column if not exists order_id bigint references joxicode_orders(id);
alter table joxicode_notifications add column if not exists is_read boolean default false;
alter table joxicode_support_tickets add column if not exists reply text;

create policy "mark read" on joxicode_notifications for update using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "admin reply" on joxicode_support_tickets for update using (joxicode_is_admin());

-- users may edit their name, never their role
revoke update on joxicode_profiles from anon, authenticated;
grant update (full_name, username) on joxicode_profiles to authenticated;
create policy "edit own profile" on joxicode_profiles for update using (id = auth.uid()) with check (id = auth.uid());
