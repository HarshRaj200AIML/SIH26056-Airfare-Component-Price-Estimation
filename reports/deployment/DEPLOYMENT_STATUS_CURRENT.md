# Current Deployment Status

Date: 2026-12-11

## GitHub

**DEPLOYED**

Public repository: https://github.com/HarshRaj200AIML/SIH26056-Airfare-Component-Price-Estimation

## Render backend

**DEPLOYED — NOT READY**

Render service: https://sih26056-airfare-component-price.onrender.com

The container starts, but `/health` reports `degraded` and `/ready` returns HTTP 503 because the latest
scikit-learn release cannot deserialize the original Phase 3 model. The same model loads successfully
with scikit-learn 1.9.1, so the runtime dependency is being pinned to that verified version. The model
artifact has not been modified or retrained.

The free instance may spin down after inactivity. Persistence and database migrations are disabled.

## Vercel frontend

**NOT DEPLOYED**

Deployment configuration was added as `frontend/vercel.json`. Vercel CLI authentication is now verified,
but frontend production deployment is waiting for a real backend URL so its API base cannot be a fake or
same-origin route that does not exist on Vercel.

No Vercel URL was fabricated.

## Streamlit Community Cloud

**NOT DEPLOYED**

A separate `streamlit_app/` application was created. It calls the FastAPI `/api/v1/predict` endpoint and
does not train or replace the model. Live deployment requires Streamlit Community Cloud account access and
the backend URL as a Streamlit secret.

No Streamlit URL was fabricated.

## Database

The Render configuration currently sets persistence disabled, making the deployment stateless unless a
managed database is configured. No PostgreSQL service or backup was created.
