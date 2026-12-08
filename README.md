# Martin Protocol — Django website

Martin Protocol is a Django 5.2 website for event bookings, quotes, newsletter signups, and editable site content. PostgreSQL is required in production; SQLite is an explicit local-only prototype option and is never selected as an automatic fallback.

## Local development

Use Python 3.12 or newer. Create and activate a virtual environment, then install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

Create the environment file and generate a private Django key:

```bash
python setup_env.py
```

For production or Supabase work, set `DATABASE_URL` in `.env` to a PostgreSQL connection string. For local prototyping only, SQLite can be enabled explicitly; there is no implicit database fallback:

```bash
LOCAL_SQLITE=1 SQLITE_PATH=./local.sqlite3 DEBUG=1 ALLOWED_HOSTS=localhost,127.0.0.1,testserver python manage.py migrate
LOCAL_SQLITE=1 SQLITE_PATH=./local.sqlite3 DEBUG=1 ALLOWED_HOSTS=localhost,127.0.0.1 python manage.py runserver 127.0.0.1:8000
```

Set the same variables on each command. `LOCAL_SQLITE=1` is refused on Vercel and must not be used for deployment. The SQLite database is a throwaway local prototype, not a Supabase backup or replacement. Keep SQLite files out of Git.

Initialize the database and start the site:

```bash
python manage.py migrate
python manage.py createcachetable
python manage.py setup_roles
python manage.py createsuperuser
python manage.py runserver
```

The `migrate` command installs the Django tables and seeds the approved website content. The cache table stores shared form rate limits and must be created once per Supabase database. The configurable admin URL is the path shown by `setup_env.py` and stored as `ADMIN_URL`; it is not a substitute for Django authentication, staff status, or model permissions.

Never commit or share `.env`, database URLs, Django keys, or Supabase S3 secrets.

## Supabase setup

The Supabase project `martin-protocol` is the configured PostgreSQL target. Its database starts empty. From Supabase **Project Settings → Database**, copy a PostgreSQL URL into `DATABASE_URL`. Prefer the session pooler for running migrations from a local machine, and use the transaction pooler for the Vercel runtime where available. Keep the database password private and percent-encode reserved characters in the URL if required.

Run `migrate`, `createcachetable`, and `setup_roles` against that project before directing production traffic to it. A fresh migration seeds the public website content. Do not enable PostgREST access to Django's internal tables; the app connects server-side using the database role. Django admin and model validation remain the application access path.

For durable admin image uploads on Vercel, create a **public** Supabase Storage bucket and enable its S3 connection. Set `SUPABASE_STORAGE_BUCKET`, `SUPABASE_STORAGE_ENDPOINT`, `SUPABASE_STORAGE_REGION`, `SUPABASE_STORAGE_ACCESS_KEY_ID`, and `SUPABASE_STORAGE_SECRET_ACCESS_KEY` using the values supplied in Supabase Storage S3 settings. The Django storage backend will then put uploaded images in that bucket. Those credentials are server-only secrets. Without this configuration, Vercel intentionally refuses to start because its function filesystem is not persistent.

## Vercel deployment

Vercel detects this Django project from `manage.py` and `WSGI_APPLICATION`. `config/wsgi.py` exports the standard WSGI `application`. `STATIC_ROOT` and the existing WhiteNoise storage are configured so Vercel can collect static assets during its Django build and serve them from its CDN. `vercel.json` sets the Django function limit and excludes the bundled ZIP and test files.

1. Import `emerson2222/martin-protocol` into Vercel and select the repository root. Keep the Python runtime at 3.12.
2. Add these **server-side environment variables** for Production and Preview: `SECRET_KEY` (generate a distinct long random value), `DATABASE_URL` (Supabase transaction-pooler URL), and all five `SUPABASE_STORAGE_*` values above. Add `SITE_URL` as the production canonical URL. Set `CSRF_TRUSTED_ORIGINS` to comma-separated `https://` origins for any custom domains; the `VERCEL_URL` and `VERCEL_PROJECT_PRODUCTION_URL` origins are added automatically.
3. Apply the database migrations from a trusted local terminal before launch. Use the Supabase session-pooler URL in your local `.env`, then run `python manage.py migrate`, `python manage.py createcachetable`, and `python manage.py setup_roles`. Do not put migration commands in the Vercel build; builds should not mutate the production database.
4. Deploy from Vercel. Vercel runs the Django app as a Python Function and collects the configured static files. Verify `/`, `/sitemap.xml`, the private admin URL, and a test image upload. Add the deployed domain to `ALLOWED_HOSTS` only if it is not represented by Vercel's `VERCEL_URL` or `VERCEL_PROJECT_PRODUCTION_URL` environment variables.
5. Configure email variables if booking alerts should reach a real inbox. Without `EMAIL_HOST` and `NOTIFY_EMAILS`, requests remain visible in the admin but no email is sent. Set `ALLOW_INDEXING=True` only after the real production content and domain are ready.

Vercel deployments must keep `DEBUG` disabled and use HTTPS redirects, secure session/CSRF cookies, and trusted forwarded-protocol handling; these controls are enforced by settings. HSTS defaults to one year on Vercel, while `HSTS_INCLUDE_SUBDOMAINS` and `HSTS_PRELOAD` stay opt-in. Keep exact hostnames in `ALLOWED_HOSTS` (wildcards are rejected). The per-IP controls trust one Vercel proxy hop by default; on other hosts, set `TRUSTED_PROXY_COUNT` only to the number of proxies you control. Create the shared cache table before enabling traffic so admin and public form rate limits can operate.

## What you manage in the admin

| Task | Where |
|---|---|
| See and follow up bookings | Bookings |
| Block a date | Unavailable dates |
| Block a date for a client | Bookings → select → "Confirm selected" |
| Quote requests | Quote requests |
| Prices and positions | Staff positions & rates |
| Newsletter list (CSV export) | Newsletter subscribers |
| Texts, contacts, social links, SEO title/description | Site settings |
| Photos, partners, occasion cards, statistics, services, "Why choose us" | Website content |

A new request does not block its date. A date shows as unavailable once a booking is **Confirmed** or you add it under **Unavailable dates**. Only one booking per date can be confirmed.

Gallery photos are displayed on `/gallery/` in horizontal rows, one row per active **Service group**. Choose one service group when adding a photo. Booking **Event types** are the canonical occasion list and can be added or renamed under **Website Content → Event types & occasion names**; an optional **Occasion card** links an event type to a homepage image. **All Occasions** remains a fixed general-purpose card. Each card can have one optional gallery destination category. Display order is assigned automatically for new items, and the responsive service layout chooses its columns automatically; editors do not need to set either value. Services inherit their staff position from the service category unless a service-specific override is set; rates and defaults remain maintained under **Staff positions & rates**.

Headings, button labels, drop-down menus, footer link columns, and the closing banner are maintained in `templates/website/sections/` and `templates/components/`. Role-backed quote triggers use related role IDs; static navigation/footer presets resolve IDs from each role's read-only stable code, so renaming a staff position does not require template edits. To manage website content through the portal, an account must have **Staff status** and the *Content editors* group; do not grant superuser status for routine work. Content editors can add and update website content and event types, but cannot access booking/customer records or delete the singleton site settings. Booking staff can process bookings and quotes but cannot edit website content. Re-run `python manage.py setup_roles` after changing the default group permission policy.

## Email alerts

Set `NOTIFY_EMAILS` and the `EMAIL_*` values in the deployment environment. Alerts contain a link only, not client details. Visitors do not get an automatic email.

## Changing the design

If you add new Tailwind classes, rebuild the CSS (Node.js required):

```bash
npm install
npm run build
```

Keep browser code in `static/js/` as native ES modules: `main.js` initializes the feature modules, while navigation, booking, quote, calendar, newsletter and shared DOM/request helpers live in focused files. `templates/base.html` loads the module entry point with `type="module"`; no bundler is required. The security policy blocks inline scripts and `onclick=`. A strict policy also blocks new outside scripts until they are allowed in `config/middleware.py`.

## Tests and checks

```bash
python manage.py test
python manage.py check --deploy
```

Run tests and checks with `LOCAL_SQLITE=1` and `SQLITE_PATH` for an isolated local prototype, or with a configured PostgreSQL `DATABASE_URL` for PostgreSQL integration checks. Before production launch, verify real email and image-upload settings, set the production canonical URL, review the privacy notice and data-protection obligations, and arrange backups for the Supabase database and Storage bucket.
