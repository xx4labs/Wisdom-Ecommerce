# Wisdom Store

This version connects the storefront to PostgreSQL. It supports catalogue search,
product details, customer registration and sign-in, a session cart, order review,
inventory reservation, private order history, and staff administration. Orders
start as awaiting payment. A staff member can cancel a pending order and release
its stock. Paystack test checkout confirms NGN payments and issues customer receipts.

The React storefront uses Tailwind CSS, shadcn/ui and Django accounts. Storefront
API requests use short-lived JWTs. Django sessions retain guest carts and support
native page loads, admin and Paystack redirects.
Customer URLs support direct visits, refresh and SPA navigation. Django serves the
page and data on the same origin and calculates pricing, stock and payment status.

The `frontend/` directory contains the React source, the HTML shell, product images and built assets. The `backend/` directory contains the Django application, migrations, tests, management commands and Python dependencies.

## Build the storefront

Install Node.js 22.12 or newer. From the repository root:

```powershell
npm.cmd ci --prefix frontend
npm.cmd run build --prefix frontend
```

Product images and the bundled JS and CSS live in `frontend/assets/`. Vite writes
fonts into `frontend/assets/fonts/`, and Django serves these files under `/assets/`. For
frontend development, run `npm.cmd run watch --prefix frontend` in a second terminal.
Django serves the built storefront at its normal URL. Run the build before
`collectstatic` for deployment and configure revalidation for the entry files
`store.js` and `store.css`. Use `npm` instead of `npm.cmd` on Linux or macOS.

## Run locally

Install Python 3.12 or later and PostgreSQL. In PostgreSQL, create a login role
named `wisdom` with a local password and a database named `wisdom` owned by that
role. Enter its password in `backend/.env` under `PGPASSWORD`. On a fresh checkout,
copy `backend/.env.example` to `backend/.env` and generate a value for
`WISDOM_SECRET_KEY` with `py -3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
Django reads the file on startup. Existing environment variables take precedence.
Run these commands from the project root in Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py seed_catalogue
.\.venv\Scripts\python.exe backend/manage.py createsuperuser
.\.venv\Scripts\python.exe backend/manage.py runserver
```

On Linux or macOS, use `python3 -m venv .venv`, run Python through
`.venv/bin/python`. Set
`PGHOST`, `PGPORT`, `PGDATABASE`, or `PGUSER` if your database uses different
settings. Generate the secret once for each installation and keep it private.

Open http://127.0.0.1:8000/ and register a customer account. Add a product,
continue to checkout, and place an order using a fictional delivery address.
Open http://127.0.0.1:8000/admin/ with the superuser account to manage the catalogue
and inspect orders and order events. To release reserved stock, select a pending
order in the staff order list and run the cancellation action.

Run `backend/manage.py test commerce` with a PostgreSQL development role that can create test
databases. The tests cover order replay, price tampering, order ownership,
CSRF rejection, staff cancellation, and simultaneous checkout of the last unit.

The Django development server is for local use. A hosted installation needs a
Python application server, PostgreSQL, HTTPS, and separately configured secrets
and static-file serving.

## Customer authentication

Customers can visit `/register/` to choose a username and password and `/login/`
to return. Existing Django accounts work with both entry points. PostgreSQL
credentials belong to the server operator.

The browser obtains a CSRF cookie from any storefront page or `GET /api/auth/csrf/`.
Send its value in the `X-CSRFToken` header on POST requests and include same-origin cookies.

| POST endpoint | Input | Result |
| --- | --- | --- |
| `/api/auth/register/` | `username`, `password1`, `password2` | Creates the account and signs in |
| `/api/auth/login/` | `username`, `password` | Signs in an existing account |
| `/api/auth/refresh/` | Browser session and refresh cookies | Rotates the refresh credential and issues an access JWT |
| `/api/auth/logout/` | Browser session and CSRF token | Revokes the browser refresh session and clears cookies |

React keeps the five-minute access token in memory and sends it in the
`Authorization: Bearer <token>` header on storefront JSON requests. The seven-day
refresh credential is stored in an HttpOnly cookie and its digest in the database.
Issued access tokens expire after five minutes. Production cookies require HTTPS.

## Deploy Django on Render with Neon and Vercel

1. Create a Neon PostgreSQL database. Copy its pooled connection string with SSL
   options into the Render environment as `DATABASE_URL`. Django uses psycopg
   directly. Existing data in a local database requires a separate data migration.
2. Create a Python Web Service on Render from the repository root. Set
   `WISDOM_DEBUG=0`, unique random values for `WISDOM_SECRET_KEY` and
   `JWT_SIGNING_KEY`, and your `PAYSTACK_SECRET_KEY` for test checkout.
   Set `WISDOM_TRUSTED_ORIGINS` and `STOREFRONT_ORIGIN` to your public
   Vercel HTTPS origin. For a custom backend domain, include its hostname in
   `WISDOM_HOSTS`. Render's assigned hostname is included automatically.
3. Use the following Render commands from the repository root.

   | Step | Command |
   | --- | --- |
   | Build | `pip install -r backend/requirements.txt && npm ci --prefix frontend && npm run build --prefix frontend && python backend/manage.py collectstatic --noinput` |
   | Migrate | `python backend/manage.py migrate --noinput` |
   | Start | `gunicorn --chdir backend commerce.wsgi:application --bind 0.0.0.0:$PORT` |

   Run migrations as a pre-deploy command on a supported plan or as a release
   step before starting the new version. For a fresh demo catalogue, run
   `python backend/manage.py seed_catalogue` once.
4. Import the repo into Vercel with `frontend` as its root directory. Set
   `RENDER_BACKEND_ORIGIN` to the public HTTPS origin of the Render service.
   The supplied Vercel build serves compiled storefront assets and forwards
   other requests to Django, which renders the page shell and handles account,
   cart and payment requests. The browser sees one origin. Database and signing
   credentials belong in the Render environment.
5. Configure the Paystack test webhook as
   `https://YOUR-RENDER-HOST/payments/webhook/`. Open the storefront on Vercel,
   register, add an item, sign out and back in, and test a complete checkout.

## Paystack test checkout

Set `PAYSTACK_SECRET_KEY` in `backend/.env` to the test secret from your
Paystack dashboard. The application only accepts keys starting with `sk_test_`.
Run migrations before starting the server. For webhook delivery, configure the
test webhook URL in Paystack to your application's public HTTPS address followed
by `/payments/webhook/`. Set `WISDOM_HOSTS` to the application's host name.
The return URL is generated from the checkout request. Use the public HTTPS
origin when starting payment. No card details or provider payloads are stored.

1. At checkout, enter a payment email and delivery address, then select **Pay with Paystack**.
   Django creates the order and opens hosted checkout for the amount shown. You can
   reopen an unpaid order from **Orders** to continue payment.
2. Complete hosted checkout with [Paystack test payment details](https://paystack.com/docs/payments/test-payments/).
3. Return to order history to read the receipt. A signed webhook can finish the
   payment even when the browser is closed. **Check payment status** also asks
   the provider for the latest transaction result. For failed or abandoned
   attempts, check the result before choosing **Retry payment**.
4. Inspect the order in Django admin for the payment attempts and event timeline.
   Provider-confirmed mismatches, duplicate successful charges across attempts,
   and money received after cancellation are flagged for manual review. Use the
   provider dashboard to reconcile these references and arrange refunds where
   required. Automatic refunds are outside this demonstration.

Schedule `python backend/manage.py expire_reservations` every minute to release unpaid
reservations after 30 minutes. The command also applies to existing pending
orders based on their creation time. Repeated runs release stock once.
Uncertain verification leaves the order unpaid and eligible for a later check.

Run `python backend/manage.py test commerce` against a disposable PostgreSQL database with
`WISDOM_DEBUG=1`. Payment tests use mocked provider responses and signed fixture
events. They exercise private order access, server-calculated amounts, payment
verification, retries, duplicate delivery, receipt display, and late payment.
