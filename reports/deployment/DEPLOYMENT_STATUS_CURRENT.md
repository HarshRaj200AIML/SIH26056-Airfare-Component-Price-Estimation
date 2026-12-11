# Current Deployment Status

Date: 2026-12-11

## GitHub

**DEPLOYED**

Public repository: https://github.com/HarshRaj200AIML/SIH26056-Airfare-Price-Estimation

## Render backend

**NOT DEPLOYED**

Deployment configuration was added as `render.yaml`, and the Dockerfile was updated to use the hosting
provider's `PORT` environment variable. Live deployment requires Render account access and the account
owner to approve creation of the service.

No Render URL was fabricated.

## Vercel frontend

**NOT DEPLOYED**

Deployment configuration was added as `frontend/vercel.json`. The Vercel CLI was invoked and two browser
login attempts were made, but `npx vercel whoami` remained logged out. Live deployment requires confirmed
Vercel authentication.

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
