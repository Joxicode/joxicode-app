-- Run this only AFTER creating the admin's account in Supabase Authentication -> Users.
-- Replace the email below with the exact email used for that Auth account.
-- This changes only the Joxicode role; it does not create or change a password.

update public.joxicode_profiles
set role = 'admin',
    is_active = true
where id = (
    select id
    from auth.users
    where lower(email) = lower('admin@yourdomain.com')
    limit 1
);

-- Verify the result:
select u.email, p.username, p.full_name, p.role, p.is_active
from auth.users u
join public.joxicode_profiles p on p.id = u.id
where lower(u.email) = lower('admin@yourdomain.com');
