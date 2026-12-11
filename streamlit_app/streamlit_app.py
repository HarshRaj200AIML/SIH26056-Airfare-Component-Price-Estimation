import os

import requests
import streamlit as st


def get_api_base_url() -> str:
    try:
        return str(st.secrets["API_BASE_URL"]).rstrip("/")
    except (KeyError, FileNotFoundError):
        return os.getenv("API_BASE_URL", "").rstrip("/")


st.set_page_config(
    page_title="SIH26056 Airfare Estimator",
    page_icon="✈",
    layout="wide",
)

st.title("SIH 2026 — Airfare Component Price Estimation")
st.caption("Problem statement SIH26056")

api_base_url = get_api_base_url()
if not api_base_url:
    st.error("API_BASE_URL is not configured. Add it to Streamlit secrets.")
    st.stop()

st.markdown(
    """
This demonstration calls the shared FastAPI backend and its original Phase 3 Random Forest model.
It does not retrain a model or generate live airfare prices.
"""
)

with st.expander("Example input"):
    st.code(
        '{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai",'
        '"duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}',
        language="json",
    )

left, right = st.columns(2)
with left:
    source_city = st.text_input("Source city", value="Delhi")
    airline = st.text_input("Airline", value="IndiGo")
    duration = st.number_input("Duration (hours)", min_value=0.25, max_value=50.0, value=2.17, step=0.25)
    cabin = st.selectbox("Cabin class", ["Economy", "Business", "Premium Economy", "First"])
with right:
    destination_city = st.text_input("Destination city", value="Mumbai")
    stops = st.selectbox("Stops", ["zero", "one", "two_or_more"])
    days_left = st.number_input("Days left to departure", min_value=1, max_value=49, value=15, step=1)

if st.button("Predict Fare", type="primary", use_container_width=True):
    payload = {
        "airline": airline.strip(),
        "source_city": source_city.strip(),
        "destination_city": destination_city.strip(),
        "duration": float(duration),
        "stops": stops,
        "days_left": int(days_left),
        "cabin": cabin,
    }
    if not all((payload["airline"], payload["source_city"], payload["destination_city"])):
        st.error("Airline, source city, and destination city are required.")
        st.stop()

    try:
        with st.spinner("Calling the FastAPI prediction service..."):
            response = requests.post(
                f"{api_base_url}/api/v1/predict",
                json=payload,
                timeout=30,
            )
        if response.status_code >= 400:
            try:
                detail = response.json().get("error", {}).get("message")
            except requests.exceptions.JSONDecodeError:
                detail = None
            st.error(detail or f"The backend returned HTTP {response.status_code}.")
        else:
            body = response.json()
            prediction = body["prediction"]
            fare = prediction["estimated_fare"]
            st.success(f"Estimated fare: ₹{fare:,.2f}")

            lower = prediction.get("lower_bound")
            upper = prediction.get("upper_bound")
            if lower is not None and upper is not None:
                st.info(f"Prediction interval: ₹{lower:,.2f} – ₹{upper:,.2f}")

            with st.expander("Model and limitations"):
                st.write(body["model"])
                st.write(prediction["interval_note"])
                st.write(body["disclaimer"])
    except requests.exceptions.Timeout:
        st.error("The backend timed out. Please try again later.")
    except requests.exceptions.RequestException as exc:
        st.error(f"Backend unavailable: {exc}")

st.divider()
st.caption(
    "The estimate is based on historical data patterns, not a live airline quotation. "
    "No departure date or booking timestamp exists in the training data."
)
