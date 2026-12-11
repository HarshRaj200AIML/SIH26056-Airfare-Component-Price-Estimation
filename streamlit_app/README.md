# SIH26056 Streamlit Demonstration

This separate Streamlit application calls the deployed FastAPI backend. It does not load or retrain
the Phase 3 model.

## Streamlit Community Cloud setup

- Repository: `HarshRaj200AIML/SIH26056-Airfare-Price-Estimation`
- Main file: `streamlit_app/streamlit_app.py`
- Python requirements: `streamlit_app/requirements.txt`
- Secret:

```toml
API_BASE_URL = "https://<render-backend-host>"
```

Do not place backend secrets or API keys in Streamlit source or frontend environment variables.
