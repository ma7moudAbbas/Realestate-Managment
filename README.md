# Real Estate Management — Odoo 17

A portfolio-quality Odoo 17 addon for managing residential and commercial property operations end to end: property inventory, tenants, lease contracts, rent payments, maintenance, CRM leads, a tenant portal, a public website listing, and a small JSON API.

Built with Odoo 17 conventions: model constraints and workflows, security groups with record rules, QWeb views and reports, scheduled actions, portal and website controllers, Odoo unit/HttpCase tests, and GitHub Actions CI.

## Screenshots

| Backend — Properties | Backend — Lease contract |
|---|---|
| ![Properties list](docs/screenshots/01-properties-backend.png) | ![Lease form](docs/screenshots/02-lease-form.png) |
| **Backend — Maintenance Kanban** | **Website — Public property listings** |
| ![Maintenance kanban](docs/screenshots/03-maintenance-kanban.png) | ![Website listings](docs/screenshots/04-website-properties.png) |
| **Website — Property detail** | **Portal — My leases** |
| ![Property detail](docs/screenshots/05-property-detail.png) | ![Portal leases](docs/screenshots/06-portal-leases.png) |

## Features

### Backend operations
- **Property portfolio**: Kanban, list, and form views; lifecycle states (`draft`, `available`, `rented`, `sold`, `cancelled`); image upload; smart buttons for leases and maintenance; PDF summary and Excel export actions.
- **Tenants**: contact details, age and unique-email validation, CRM lead source, lease smart button, and one-click portal user creation linked to the tenant record.
- **Leases**: sequence-generated references; date, financial, and overlapping-lease constraints; Draft → Active → Expired/Cancelled workflow; automated property state synchronization; payment and maintenance cost totals; lease PDF report.
- **Payments**: `lease.payment` model with method-based sequences (cash, check, bank transfer, credit card, other), payment states, late-fee fields, and computed lease totals per method.
- **Maintenance**: urgency, issue type, assignment, scheduled/completion dates, costs, New → In Progress → Done/Cancelled workflow, Kanban grouped by status, and maintenance report wizard.
- **CRM integration**: extended `crm.lead` with interested property type and preferred budget.
- **Scheduled actions**: lease auto-expiry, payment reminders, maintenance scheduling/reminders, and payment state updates.
- **Reports & wizards**: property summary, lease summary, maintenance summary, maintenance report wizard, rent-roll wizard, and Excel export.
- **Security**: manager and agent roles with ACLs and record rules; portal users only see their own tenant data.

### Website & portal
- **Public listings** at `/` (also `/properties`): fresh installs configure the default website homepage as the property catalog, showing only `available` and active properties with filters by type/price/bedrooms, pagination, and property cards with images.
- **Property detail pages** at `/property/<id>[/<slug>]`: available properties are public; rented properties are visible to the owning tenant and authorized internal users; hidden records return 404.
- **Property images** served through `/real_estate/property/<id>/image` with visibility checks (no public model ACL exposure).
- **Tenant portal**: `/my/leases`, `/my/maintenance`, `/my/property`, and counter values for the tenant linked to the logged-in portal user.
- **Customer portal home**: counters for leases, maintenance requests, and properties wired into Odoo's portal counter API.

### Integrations
- **REST API (v1)** under `/api/v1`: JSON endpoints for properties, tenants, leases, auth check, and CRM lead creation, secured with Odoo API keys and Odoo ACLs/record rules. See [REST API (v1)](#rest-api-v1) below.

## Core Workflow

```mermaid
flowchart LR
    CRM[CRM Lead] --> Tenant[Tenant]
    Tenant --> Lease[Lease Contract]
    Property[Property] --> Lease
    Lease --> Payment[Rent Payment]
    Lease --> Maintenance[Maintenance Request]
    Property --> Maintenance
    Lease --> Portal[Tenant Portal]
    Property --> Website[Public Website]
```

## Key Models

| Model | Purpose |
|---|---|
| `real_estate.property` | Property inventory, specifications, images, lifecycle state, and related leases/maintenance |
| `real_estate.tenant` | Tenant profiles, CRM source link, portal user link, and lease statistics |
| `real_estate.lease` | Lease contracts, date/overlap validation, workflows, payment and maintenance totals |
| `lease.payment` | Rent payments, payment method, due/paid dates, and state |
| `real_estate.maintenance.request` | Maintenance requests, urgency, assignments, scheduling, and costs |
| `res.users` | Standard Odoo users used for internal agents/managers and tenant portal accounts |
| `crm.lead` | Extended with property type and preferred budget |

## Demo Data

When demo data is enabled, the addon loads a realistic 2026 property portfolio:

- 7 properties covering Available, Rented, Sold, and Cancelled states, with generated illustration images
- 4 tenants (individuals and a company), 3 CRM leads, and a linked portal user for Sara Ben Ali
- 4 leases covering Active, Draft, and Expired states
- 8 payments across bank transfer, cash, check, and pending states
- 4 maintenance requests covering New, In Progress, and Done states with recorded costs
- Demo website name and logo

**Demo-only portal credentials:** `sara.benali@example.com` / `demo`.

These credentials exist only in demo data for reviewing the tenant portal. Delete or replace demo users before any real deployment.

## Installation

**Requirements:** Odoo 17 (Community or Enterprise), PostgreSQL, Python 3.10+, `xlsxwriter` Python package, and `wkhtmltopdf` (for PDF reports). Docker Compose can provide everything needed for a local demo.

### Quick Start with Docker

The repository includes a self-contained Docker Compose stack (Odoo 17 + PostgreSQL 15) that initializes a demo database on first start:

```bash
docker compose up -d
```

- First start pulls the images and initializes the `realestate` database with demo data (about 2–3 minutes).
- Open http://localhost:8069 — the homepage shows the available property listings. Open http://localhost:8069/web and log in with `admin` / `admin` for the backend; the tenant portal demo account is `sara.benali@example.com` / `demo`.
- Use another host port with `ODOO_PORT=8070 docker compose up -d`.
- Stop the stack with `docker compose down`; reset the database and demo data with `docker compose down -v`.
- The stack uses fixed local-only credentials (`odoo` / `odoo` for PostgreSQL and `admin` / `admin` for Odoo); do not expose it publicly.

The repository is mounted read-only at `/mnt/extra-addons/real_estate`; use `docker compose down -v && docker compose up -d` to reinitialize the demo database from scratch. The stack is defined in `docker-compose.yml`, `docker/entrypoint.sh`, and `docker/odoo.conf`.

### Manual Installation

1. Copy this directory into an Odoo 17 addons path, for example `custom_addons/real_estate`.
2. Add `custom_addons` to `addons_path` in your Odoo configuration.
3. Install the Python dependency: `pip install xlsxwriter`.
4. Update the apps list and install **Real Estate Management**, or install from the command line:

```bash
source venv_17/bin/activate
python odoo/odoo-bin -c Odoo_17.conf -d your_database \
  -i real_estate --stop-after-init
```

To include demo data, leave demo data enabled for the database (Odoo default during initial setup). The addon depends on `base`, `mail`, `crm`, `portal`, and `website`.

Fresh installs set the default website's Homepage URL to `/properties`, so visiting `/` serves the public property catalog. On an existing database where the addon was installed earlier, set **Website → Configuration → Settings → Homepage URL** to `/properties` manually if needed.

## Security

- **Groups:** `Real Estate / Manager / Administrator` (`real_estate.group_property_manager`) and `Real Estate / Agent` (`real_estate.group_agent`).
- **Model ACLs:** defined in `security/ir.model.access.csv`; agents can read/write records but cannot unlink or create certain restricted records, while managers have full access.
- **Record rules:** defined in `security/system_security.xml`. Agents see properties assigned to them or unassigned, leases they are responsible for or unassigned, and related payments/maintenance; managers see all records.
- **Portal isolation:** portal controllers resolve the tenant from the logged-in user (`res.users` → `real_estate.tenant`), and property detail/image routes enforce visibility checks. Portal pages never expose other tenants' leases, maintenance, or properties.
- **API security:** API keys are verified server-side, the request runs as the key's user, and Odoo ACLs/record rules still apply. Write endpoints require the property manager group; CRM lead creation requires CRM create access.
- Never commit credentials or API keys. Revoke keys that are no longer needed.

## REST API (v1)

The addon exposes a small JSON API under `/api/v1` for external integrations. It is intentionally compact and secondary to the Odoo backend workflows.

### Authentication

1. In Odoo, open **Preferences → Account Security → New API Key** and create a key.
2. Send it as a bearer token: `Authorization: Bearer <api_key>`.
3. Requests run as the API key's Odoo user; Odoo ACLs and record rules apply.
   - Read endpoints require read access to the model.
   - Write endpoints require the **Real Estate / Manager / Administrator** group.
   - CRM lead creation requires CRM create access (for example a Salesperson).

### Endpoints

| Method | Path | Access | Description |
|---|---|---|---|
| `GET` | `/api/v1/auth/check` | Any valid key | Return the authenticated user |
| `GET` | `/api/v1/properties` | Read access | List properties (`state`, `property_type`, `limit`, `offset`) |
| `POST` | `/api/v1/properties` | Manager | Create a property |
| `GET` | `/api/v1/properties/<id>` | Read access | Read a property |
| `PUT`, `PATCH` | `/api/v1/properties/<id>` | Manager | Update a property |
| `DELETE` | `/api/v1/properties/<id>` | Manager | Delete an unused property |
| `GET` | `/api/v1/tenants` | Read access | List tenants (`email`, `name`, `limit`, `offset`) |
| `POST` | `/api/v1/tenants` | Manager | Create a tenant (`created_by_api = True`) |
| `GET` | `/api/v1/tenants/<id>` | Read access | Read a tenant |
| `PUT`, `PATCH` | `/api/v1/tenants/<id>` | Manager | Update a tenant |
| `DELETE` | `/api/v1/tenants/<id>` | Manager | Delete a tenant without leases |
| `GET` | `/api/v1/leases` | Read access | List leases (`tenant_id`, `property_id`, `state`, `limit`, `offset`) |
| `POST` | `/api/v1/leases` | Manager | Create a draft lease |
| `GET` | `/api/v1/leases/<id>` | Read access | Read a lease |
| `POST` | `/api/v1/crm-leads` | CRM create access | Create a CRM lead from a prospect |

### Conventions

- JSON request and response bodies (`Content-Type: application/json`).
- Success responses: `{"status": "success", "data": ...}`.
- List responses also include `count`, `limit` (default 20, max 100), and `offset`.
- Errors: `{"status": "error", "message": "..."}` with HTTP status codes:
  `400` validation, `401` unauthorized, `403` forbidden, `404` not found,
  `409` conflicting related records, and `500` unexpected server error.

### Examples

```bash
export ODOO_URL="http://localhost:8069"
export API_KEY="your_odoo_api_key"

# Check the API key and authenticated user
curl -s -H "Authorization: Bearer $API_KEY" \
  "$ODOO_URL/api/v1/auth/check"

# Create a property
curl -s -X POST "$ODOO_URL/api/v1/properties" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Sea View Villa", "price": 2500, "bedrooms": 4, "property_type": "villa"}'

# List available properties
curl -s -H "Authorization: Bearer $API_KEY" \
  "$ODOO_URL/api/v1/properties?state=available&limit=10&offset=0"

# Create a lead
curl -s -X POST "$ODOO_URL/api/v1/crm-leads" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Prospect", "email": "prospect@example.com", "property_type": "apartment"}'
```

## Testing & CI

- **Lint:** `ruff check .` (configuration in `ruff.toml`).
- **Odoo test suite:** 45 test methods covering models, constraints, workflows, security ACLs/record rules, API endpoints, portal isolation, and website listings/detail pages.

Run the full test suite against a scratch database:

```bash
python odoo/odoo-bin -c Odoo_17.conf -d test_real_estate \
  -i real_estate --without-demo=all \
  --test-enable --test-tags /real_estate \
  --stop-after-init
```

The workflow in `.github/workflows/ci.yml` runs:
- a **Lint (ruff)** job;
- an **Odoo 17 Tests** job using PostgreSQL 15 and Odoo 17.0 source, installing dependencies, and running the module tests with `--without-demo=all`.

Tests are written with Odoo's `TransactionCase` and `HttpCase` and are tagged `post_install`, so they do not depend on demo data.

## Project Structure

```text
real_estate/
├── __init__.py
├── __manifest__.py
├── controllers/
│   ├── api/                # Versioned JSON API (/api/v1)
│   ├── excel_controller.py # Excel export endpoint
│   ├── main.py             # Public website listings, detail page, images
│   └── portal.py           # Tenant portal routes and counters
├── models/                 # Property, tenant, lease, payment, maintenance, CRM
├── views/                  # Backend views, portal/website templates, menus
├── wizard/                 # Lease, tenant, maintenance, report, rent-roll wizards
├── report/                 # QWeb PDF reports and report actions
├── security/               # Groups, ACLs, record rules
├── data/                   # Sequences and default website homepage
├── demo/                   # Demo records and demo images
├── tests/                  # Odoo unit and HttpCase tests
├── docs/screenshots/       # Portfolio screenshots
├── docker/                 # Docker Compose Odoo configuration and entrypoint
├── docker-compose.yml      # One-command demo stack (Odoo 17 + PostgreSQL 15)
├── .github/workflows/      # GitHub Actions CI
├── ruff.toml
└── README.md
```

## Limitations

- **Single company:** the real estate models do not define a `company_id` field or multi-company record rules. Install the addon in a single-company database or add company scoping before using it across multiple companies.
- **No accounting integration:** `lease.payment` tracks rent collection states independently from Odoo Accounting invoices and journal entries.

## Author & License

**Author:** Mahmoud Abbas Mohamed — [github.com/ma7moudAbbas](https://github.com/ma7moudAbbas)

**License:** LGPL-3
