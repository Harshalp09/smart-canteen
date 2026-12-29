# Smart Canteen Management System — Final Project

A full-stack canteen ordering and operations application built with the requested stack:

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (responsive, modern green/white interface)
- **Backend:** Python 3.11+ and FastAPI
- **Database:** MySQL 8+ (manage it with MySQL Workbench)
- **ORM:** SQLAlchemy 2
- **Live updates:** WebSockets
- **AI:** OpenAI-compatible chat-completions integration (OpenAI, Groq-compatible endpoints, or another compatible provider), plus data-grounded operational analytics and customer recommendations
- **Payments:** Razorpay integration (optional; use test keys first)

No demo login accounts are hard-coded. Customers register themselves; the first administrator is provisioned through a command-line utility; admins create chef and staff accounts from the admin dashboard.

## 1. Project features

### Authentication and access control
- Customer self-registration; public registration cannot select an elevated role.
- Admin-created chef and service-staff accounts.
- Role-protected APIs and separate role-specific dashboard views: customer, admin, chef, service staff.
- PBKDF2-HMAC-SHA256 password hashing with per-password salt.
- Short-lived JWT access token and HttpOnly refresh cookie with refresh-token rotation and family revocation on reuse detection.
- Login and password-reset request throttling (in-process; use Redis for multi-worker production deployments).
- Forgot-password / reset-password flow with one-time, 20-minute tokens. SMTP sends reset email when configured; development mode returns a reset token for local testing.
- Logout revokes the refresh token.

### Customer experience
- Responsive food menu, category filters, search, item availability and stock display.
- Cart quantity controls and server-calculated checkout quote.
- Discount breakdown: customer loyalty tier, best-selling dish offer, and repeat-purchase offer.
- Server recalculates final prices and discounts during order creation; client-side totals are never trusted.
- Table QR ordering: QR codes open the menu with a table code; the code is stored with the order.
- Order history and live order status updates.
- Customer-specific recommendations using past purchase history and popular available items.
- Feedback for completed orders.

### Admin workspace
- Live totals for orders, paid revenue, active orders and available chefs.
- Create/deactivate chef and service-staff accounts.
- Create, update, hide and publish food menu items.
- Manage ingredient inventory, opening stock, stock adjustments and low-stock alerts.
- Configure food recipes through the recipe API so ingredient stock is deducted when orders are placed.
- Generate table QR codes.
- AI operations insights and natural-language operations copilot.
- Export order reports as CSV.

### Chef workspace
- Chef-specific order queue.
- Move orders from pending to preparing and then ready.
- Set attendance to available, absent, on break or busy.
- Specialty food availability is recalculated from chef attendance. Specialty items are hidden from customers when no matching chef is available.

### Service-staff workspace
- Ready-for-delivery queue.
- Mark ready orders completed.
- Record counter payments.
- Live updates when the kitchen marks orders ready.

### Inventory and discounts
- Food portion stock is decremented at order placement and restored when an order is cancelled.
- Optional ingredient recipes support ingredient-level stock deduction and cancellation restoration.
- Low-stock alerts compare stock against reorder level.
- Loyalty discount tiers: 5% after 5 completed orders, 7% after 12, 10% after 25.
- Best-seller offer: 5% on a dish after 10 units have previously been sold.
- Repeat-purchase offer: 3% on dishes the customer has ordered before.
- Discounts are capped at the order subtotal and recalculated on the server.

### AI implementation
- `POST /api/ai/ask` sends a natural-language question and live canteen context to the configured OpenAI-compatible model.
- `GET /api/ai/insights` summarizes live queue, best sellers and low-stock ingredients.
- `GET /api/ai/recommendations` ranks available menu items using the customer's previous purchases and trending status.
- If no AI key is configured, the copilot explicitly returns a local analytics fallback; it does not pretend that a generative model ran.
- AI responses are advisory. Do not use them as the source of truth for prices, stock, payment state or permissions.

## 2. Folder structure

```text
smart-canteen-final/
├── backend/
│   ├── routes/             # auth, menu, orders, operations, AI, payments, reports, QR
│   ├── services/           # discount, availability, email services
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── security.py
│   ├── realtime.py
│   ├── main.py
│   └── create_admin.py
├── database/
│   ├── schema.sql          # complete MySQL schema and DB-user setup
│   └── seed_menu.py        # optional sample food and ingredient records
├── frontend/
│   ├── css/style.css
│   ├── js/app.js
│   ├── index.html
│   ├── forgot-password.html
│   └── reset-password.html
├── tests/
├── uploads/
├── .env.example
├── requirements.txt
├── setup_windows.ps1
└── run_windows.ps1
```

## 3. Windows setup (PowerShell + MySQL Workbench)

### Step A — Extract the ZIP

Extract the downloaded `smart-canteen-final.zip` to a folder, for example:

```text
D:\smart-canteen-final
```

Open that folder in VS Code.

### Step B — Create the database

1. Start your MySQL Server.
2. Open MySQL Workbench and connect with your MySQL administrator/root connection.
3. Open `database/schema.sql` and execute the entire script.
4. The script creates a separate database named `smart_canteen_final_db` and a restricted application user named `canteen_user`.
5. The example SQL password is `CanteenDB26SecureX9`. Change it in the SQL script before execution if desired, then use the same password in `.env`.

**Important:** This final project intentionally uses a new database name so it does not overwrite the earlier `smart_canteen_db` database or its existing `master@gmail.com` account. The new project has its own admin account created in Step E.

### Step C — Create and activate a virtual environment

In VS Code PowerShell, from the project root:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
```

If you already have an active virtual environment, do not create another one inside it. Activate the existing environment instead.

Install packages:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Step D — Configure `.env`

Copy the example file:

```powershell
Copy-Item .env.example .env
```

Generate a secure secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open `.env` and set:

```env
SECRET_KEY=PASTE_THE_GENERATED_SECRET_HERE
DATABASE_URL=mysql+pymysql://canteen_user:CanteenDB26SecureX9@127.0.0.1:3306/smart_canteen_final_db?charset=utf8mb4
```

If you changed the SQL user's password, update the URL. URL-encode special characters in a database password. Keep `.env` private and never commit it.

### Step E — Create the first admin account

```powershell
python -m backend.create_admin
```

Enter the admin name, email and a password of at least 12 characters. This is the real admin login; there are no shared demo credentials.

### Step F — Add initial menu and inventory records

Optional sample menu and ingredient records:

```powershell
python -m database.seed_menu
```

This command does not create any demo users. You can also add menu items and staff through the admin dashboard.

### Step G — Start the application

```powershell
python -m uvicorn backend.main:app --reload
```

Open:

- App: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/health

### Step H — Create chefs and service staff

1. Sign in with the admin account created in Step E.
2. Open **Manage your canteen → Create staff account**.
3. Create a chef with a specialization such as `Chinese`, `South Indian`, `Fast Food`, or `General`.
4. Create service staff using the same form.
5. The chef signs in and changes attendance to **Available**. Specialty food items become orderable only when a matching chef is available.

## 4. Configure optional integrations

### AI copilot

Set these values in `.env` using an API key from your chosen provider:

```env
AI_API_KEY=your_provider_api_key
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
```

For another OpenAI-compatible provider, use that provider's documented base URL and a currently supported model ID. Restart Uvicorn after changing `.env`. AI requests are made server-side; never put the API key in frontend JavaScript.

### Razorpay payments

Use Razorpay test credentials first:

```env
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_test_key_secret
```

The frontend opens Razorpay Checkout for UPI/card/wallet selections. The backend verifies the checkout signature before marking an order paid. Counter payments are recorded by authorized staff/admin. Before accepting real payments, add provider webhooks, reconcile captured/refunded status from Razorpay's API, and test failure/cancellation/refund cases.

### Gmail password reset

Use a Google App Password (not your normal Gmail password):

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-google-app-password
SMTP_FROM=your-email@gmail.com
```

Without SMTP, local development mode returns a one-time reset token in the forgot-password API response. Do not expose this development behavior in a public deployment.

## 5. Important API endpoints

| Area | Endpoint | Access |
|---|---|---|
| Register | `POST /api/auth/register` | Public; customer only |
| Login | `POST /api/auth/login` | Public |
| Refresh | `POST /api/auth/refresh` | HttpOnly refresh cookie |
| Forgot/reset password | `POST /api/auth/forgot-password`, `/api/auth/reset-password` | Public, throttled |
| Current user | `GET /api/auth/me` | Authenticated |
| Menu | `GET /api/menu` | Public |
| Create/update menu | `POST /api/menu`, `PATCH /api/menu/{id}` | Admin |
| Quote/order | `POST /api/orders/quote`, `POST /api/orders` | Customer |
| Orders | `GET /api/orders` | Role filtered |
| Update order | `PATCH /api/orders/{id}/status` | Admin/chef/staff with transition rules |
| Admin analytics | `GET /api/operations/analytics` | Admin |
| Staff accounts | `GET/POST /api/operations/users` | Admin |
| Inventory | `GET/POST /api/operations/inventory` | Admin/chef/staff or admin for writes |
| Recipe mapping | `GET/PUT /api/operations/recipes/{food_id}` | Admin/chef read; admin write |
| AI insights | `GET /api/ai/insights` | Admin |
| AI copilot | `POST /api/ai/ask` | Admin/chef/staff |
| Recommendations | `GET /api/ai/recommendations` | Customer |
| Razorpay | `/api/payments/razorpay/*` | Customer |
| Feedback | `POST /api/feedback` | Customer |
| CSV report | `GET /api/reports/orders.csv` | Admin |
| Table QR | `GET /api/qr/table/{table_code}` | Public |
| Live updates | `WS /ws?token=ACCESS_TOKEN` | Authenticated |

## 6. Operational workflow

1. Admin creates chef and staff accounts and publishes menu items.
2. Chef signs in and marks attendance available.
3. Customer registers/logs in, browses the live menu, adds items and checks the server-generated discount breakdown.
4. Customer places the order. Food portions and any configured recipe ingredients are deducted transactionally.
5. Chef receives the live order event, marks it preparing, then ready.
6. Service staff sees the ready order, serves it, records counter payment if applicable, and marks it completed.
7. Admin monitors paid revenue, order volume, inventory and AI insights; exports CSV reports.

## 7. Important engineering notes and production hardening

This is a runnable full-stack project foundation, but no generated project should be described as production-certified without deployment-specific testing. Before a real canteen launch:

- Use HTTPS and set `COOKIE_SECURE=true`.
- Put the app behind a production ASGI server/reverse proxy; do not use `--reload` in production.
- Move rate limiting and WebSocket event fan-out to Redis for multiple workers/instances. Current in-memory rate limiting and WebSocket manager are for local/single-process use.
- Add Alembic migrations before changing live database models. `Base.metadata.create_all()` creates missing tables but does not migrate existing columns.
- Add automated integration tests against a disposable MySQL database, backups, structured logging, monitoring and audit review.
- Configure WebSocket auth with a short-lived one-time ticket rather than a query-string JWT if exposed to untrusted networks; query strings may appear in access logs.
- Add CSRF protection if changing the refresh-cookie architecture or allowing cross-site requests.
- Complete payment webhooks, provider-side payment status reconciliation, refund workflows and idempotency before live payments.
- Add recipe mappings for each dish before relying on ingredient-level stock deduction. Food portion stock still works without recipes.
- Train/validate demand forecasting on real order history. Current AI copilot is a real provider-backed LLM integration when configured; baseline insights/recommendations are data-driven rules, not a trained forecasting model.
- Review local food safety, tax, privacy and payment compliance requirements before public operation.

## 8. Troubleshooting

- **1045 Access denied:** execute the user creation section of `database/schema.sql` from a MySQL Workbench root/admin connection, then make the SQL password match `.env`.
- **Unknown column/table:** this project uses `smart_canteen_final_db` with the included schema. Do not point it at the earlier starter database; `create_all` is not a migration tool.
- **SECRET_KEY error:** generate a fresh 48-byte URL-safe secret and place it in `.env`.
- **No food appears:** run `python -m database.seed_menu`, or create menu items in the admin dashboard. Specialty items require a matching chef marked available.
- **AI says provider not configured:** set `AI_API_KEY`, `AI_BASE_URL` and `AI_MODEL`, then restart the backend.
- **Razorpay unavailable:** configure test keys and restart the backend. Counter checkout can be tested without Razorpay.
- **Password reset email not delivered:** configure Gmail App Password SMTP settings; without SMTP, use the local development reset token response.
