# Aster POS — AI-Powered Smart Point of Sale

A full-stack, bilingual-ready retail platform for checkout, stock management, demand forecasting, and purchasing recommendations.

## Architecture

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4, Lucide icons, Recharts, TanStack Query.
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic Settings.
- **Database:** SQLite for convenient local development; PostgreSQL supported through `DATABASE_URL`.
- **AI:** Pandas, scikit-learn, optional XGBoost. Forecasts are only returned when a model has actually been trained on sufficient data.

## Quick start

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Visit http://localhost:5173. API documentation: http://localhost:8000/docs.

The UI uses clearly labeled **sample preview data** when the API is unavailable or the database is empty; it never represents them as actual transactions or predictions.

## Core features

- Responsive cashier interface, product search, cart controls, and checkout submission
- Transactional inventory decrease on checkout, stock validation, sale detail history
- Product catalog, inventory dashboard, sales analytics, low-stock alerts
- Reusable design system and accessible interaction patterns
- Forecasting training pipeline with a time-based holdout test
- Docker Compose local PostgreSQL setup

## Next steps / production hardening

Authentication and RBAC, migrations with Alembic, fiscal rules, returns/refunds, printing, scanner keyboard wedge support, multi-branch stock locations, vendor purchase orders, and training orchestration must be implemented and validated before using this application in real stores.

## Design contract

See [UI/UX standards](docs/UX_STANDARDS.md), including typography, spacing, color contrast, interaction states, accessibility, responsive behavior, and real-data integrity.
