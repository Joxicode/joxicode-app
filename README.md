# Joxicode Technologies App

**Turning Ideas into Digital Solutions**

A Flet + Python application for Joxicode Technologies, connected to an existing Supabase project. All application-owned database objects use the `joxicode_` prefix so they remain separate from other apps sharing the same Supabase project.

## What is included

- Email/password signup and login through Supabase Auth
- Separate user and admin dashboards
- Lessons and ebook catalogue
- Project quote requests (desktop, web, mobile, AI and other)
- Direct bank-transfer payment submission for manual verification
- In-app support tickets and notifications
- Admin publishing, payment review, project/support/user views and broadcast notifications
- Five-second in-app branded splash screen and Joxicode logo
- Render deployment configuration

## Important: how the first admin account works

There are two separate things:
1. **Supabase Auth account** = the email and password used to sign in.
2. **Joxicode admin role** = a role value in `public.joxicode_profiles` that tells the app to open the admin dashboard.

The SQL Editor should NOT be used to create or store a password. Supabase Auth securely hashes and manages passwords. You create the account first, then use one small SQL command to grant that account the Joxicode admin role.

### Step-by-step first admin setup

**Step 1 — Run the database SQL once**

1. Open your existing Supabase project.
2. Open **SQL Editor**.
3. Click **New query**.
4. Open this project's `supabase/schema.sql` file on your computer.
5. Copy the entire SQL file and paste it into the SQL Editor.
6. Click **Run**.
7. Confirm the query completes successfully.

This creates only `joxicode_*` tables/functions/policies. It does not replace your other app tables. Do not run the old generic schema that creates tables named only `profiles`, `lessons`, etc.

**Step 2 — Create the admin login account**

1. In the same Supabase project, open **Authentication → Users**.
2. Click **Add user** / **Create new user**.
3. Enter the admin email address you want to use.
4. Enter a strong password that you keep private.
5. If Supabase offers an email-confirmation option, create/confirm the account according to your project settings.
6. Save the user.

You can also create this account using the Joxicode app's Sign up screen. If email confirmation is enabled, confirm the email before signing in.

**Step 3 — Give that account the admin role**

1. Return to **SQL Editor** and click **New query**.
2. Paste the SQL below, replacing `admin@yourdomain.com` with the exact email you created in Step 2.
3. Click **Run**.

```sql
update public.joxicode_profiles
set role = 'admin', is_active = true
where id = (
    select id
    from auth.users
    where lower(email) = lower('admin@yourdomain.com')
    limit 1
);
```

4. You should see that one row was updated. If zero rows were updated, the Auth account was not created in this Supabase project or the email does not match.
5. Sign out of the Joxicode app if already signed in, then sign in again with the admin email and password.
6. The app will now open the **Admin Control Centre**.

**Do not put the password in SQL. Do not share your Supabase service-role key.** The app uses the Supabase anon/publishable key; the admin role is checked using database row-level security.

### Check whether the admin role was applied

Run this in SQL Editor, replacing the email:

```sql
select u.email, p.username, p.full_name, p.role, p.is_active
from auth.users u
join public.joxicode_profiles p on p.id = u.id
where lower(u.email) = lower('admin@yourdomain.com');
```

Expected result: `role = admin` and `is_active = true`.

## Configure environment variables

Copy `.env.example` values into your hosting environment. Required:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`

Payment account display settings:

- `PAYMENT_BANK_NAME`
- `PAYMENT_ACCOUNT_NAME`
- `PAYMENT_ACCOUNT_NUMBER`

Set these in **Render → your service → Environment**. Never use a Supabase service-role key in this client app.

## Run locally

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

## Deploy to Render

1. Upload this project to a GitHub repository.
2. In Render, create a **New Web Service** and connect that repository.
3. Use the Python runtime.
4. Build command: `pip install -r requirements.txt`
5. Start command: `python main.py`
6. Add the environment variables above.
7. Deploy.

The app's `render.yaml` also contains the service configuration. Confirm the service is configured as a Flet web app on your Render account; if your Render workspace requires a specific Flet deployment command, use the current Flet deployment instructions for your installed Flet version.

## Important operational notes

- Bank transfers are **manually reviewed** by an admin. This app does not connect to a bank or automatically confirm transfers.
- Admin payment verification marks a payment submission as verified and notifies the user. It does not independently prove that a bank transfer happened.
- Lesson and ebook records are catalogue entries. Ebook file hosting/download entitlements and course lesson delivery need to be connected to actual content/storage before selling access.
- Admin role promotion is a one-time setup per admin account. Do not promote ordinary users.
- Render hosting provides the web app. It does not automatically produce an Android APK. A separate Flet mobile build from a supported development machine is required for an installable Android app.
- The five-second splash is an in-app splash after the Flet app starts; it is not a guaranteed native operating-system launch screen.

## Database isolation

All app tables are named `joxicode_*`, including:
`joxicode_profiles`, `joxicode_lessons`, `joxicode_ebooks`, `joxicode_project_requests`, `joxicode_payment_submissions`, `joxicode_notifications`, `joxicode_support_tickets`, `joxicode_enrollments`, and `joxicode_ebook_purchases`.

The SQL creates a Joxicode-only profile trigger on Supabase Auth users. It does not edit other apps' profile tables.
