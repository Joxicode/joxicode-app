# Joxicode Technologies App

Cross-platform Joxicode learning and project portal built with Python + Flet and Supabase.

## Included in this starter

- Python/Flet application in `main.py`
- Python-drawn Joxicode brand mark in `logo.py`
- Five-second in-app splash screen, then authentication
- Supabase email/password authentication
- User dashboard: lessons, ebooks, quote requests, bank-transfer payment submission, notifications and support
- Separate admin dashboard: publish lessons/ebooks, review submitted transfers, view users/projects/support and broadcast notifications
- Supabase schema and Row Level Security policies in `supabase/schema.sql`
- Render deployment configuration

## Important startup-screen distinction

`logo.py` draws the Joxicode logo instead of showing the Flet logo inside the app. The five-second splash is shown after the Flet runtime starts. The very first native boot frame is controlled by the platform build configuration; configure the native Android/iOS splash in the Flet build settings if you need the logo to appear before Python starts.

## 1. Create Supabase backend

1. Create or select your Supabase project.
2. Open **SQL Editor**.
3. Open `supabase/schema.sql`, copy all SQL and run it.
4. Open **Project Settings → API** and copy the Project URL and anon/publishable key.
5. Do not use the `service_role` key in this client app.

## 2. Configure locally

1. Install Python 3.12.
2. Extract this ZIP.
3. Copy `.env.example` to `.env`.
4. Fill in `SUPABASE_URL`, `SUPABASE_ANON_KEY` and the public bank-transfer details.
5. Open a terminal in the extracted folder:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
flet run main.py
```

For browser testing:

```bash
flet run --web main.py
```

## 3. Create the administrator account safely

Do not store a username/password in SQL. Supabase Auth securely stores password hashes and handles login.

1. Open the app and create your administrator account with your admin email and a strong password.
2. In Supabase, open **Authentication → Users** and copy that user's UUID.
3. In **SQL Editor**, run:

```sql
update public.profiles
set role = 'admin'
where id = 'PASTE-THE-AUTH-USER-UUID-HERE';
```

4. Sign out and sign in again. The account will open the admin dashboard.
5. Keep the admin email secure and enable MFA in Supabase when ready.

The app does not support a separate username-only login yet: users authenticate with their email and password. Username is stored as a profile/display field.

## 4. Upload to GitHub from your laptop

1. Create a new private GitHub repository named `joxicode-app`.
2. Extract the ZIP.
3. Open the folder in GitHub Desktop.
4. Choose **Add an Existing Repository** and select the extracted folder (or clone the empty repo into a folder and copy the project files into it).
5. Review the changed files, enter a commit message such as `Initial Joxicode app`, then click **Commit to main**.
6. Click **Publish repository** / **Push origin**.
7. Confirm `.env` is not in the repository. `.gitignore` excludes it.

## 5. Deploy the web app to Render

1. Sign in to Render and choose **New → Web Service**.
2. Connect the GitHub repository.
3. Runtime: Python.
4. Build command: `pip install -r requirements.txt`
5. Start command: `flet run --web --host 0.0.0.0 --port $PORT main.py`
6. Add environment variables:
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `PAYMENT_BANK_NAME`
   - `PAYMENT_ACCOUNT_NAME`
   - `PAYMENT_ACCOUNT_NUMBER`
7. Deploy. Render will provide the public web URL.

The included `render.yaml` can also be used as a Blueprint configuration. Confirm the service start command and environment variables in the Render dashboard before deploying.

## 6. Build downloadable Android APK

Build on your Windows laptop (not on the Render web service):

```bash
pip install -r requirements.txt
flet build apk --project joxicode --org com.joxicode --product "Joxicode" --build-version 1.0.0
```

The APK is generated under the build output directory (Flet prints the exact output path). Test it on a physical Android device before distributing it. For Play Store release, create a signed Android App Bundle (AAB), configure signing, privacy policy, and store listing.

For Windows desktop:

```bash
flet build windows --project joxicode --org com.joxicode --product "Joxicode"
```

Flet build prerequisites and platform support can change; consult the official publishing guide:
https://flet.dev/docs/publish/

## 7. Suggested first content

After the admin account is active, sign into the admin dashboard and publish:
- Python Programming
- Django Full-Stack Web Development
- Data Science with Python
- AI Tools and Prompt Engineering
- AI Automation and Chatbot Development
- Database Design and REST APIs
- Cybersecurity Fundamentals

Add ebook titles, prices and descriptions. The ebook table currently stores metadata; add Supabase Storage upload/download controls before selling downloadable files.

## 8. Direct bank transfer workflow

1. Admin configures the receiving bank details in Render environment variables.
2. Customer transfers outside the app.
3. Customer submits amount, purpose and transfer reference.
4. Admin checks the actual bank statement/transaction independently.
5. Admin marks the submission verified. The app sends a notification.

**Important:** this starter does not automatically verify bank transfers and does not automatically grant course/ebook entitlements. Never activate access solely because a customer entered a reference. Add a dedicated purchases/enrolments/entitlements table and link verified payments to purchased items before launching paid digital delivery.

## Before public launch

This is a functional starter foundation, not a finished audited production platform. Complete these items before accepting customers:
- Add secure course enrolments and ebook purchase entitlements.
- Add Supabase Storage for ebook files and protected download links.
- Add admin editing/deleting, project status updates and support replies.
- Add payment audit trail, duplicate-reference checks and reconciliation.
- Add privacy policy, terms, refund policy and contact details.
- Add server-side rate limiting / abuse controls and test RLS with separate user accounts.
- Add automated tests and backups.

Never put the Supabase service-role key, banking login details, OTPs or passwords in the app or GitHub.
