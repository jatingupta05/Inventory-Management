import os
import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

def request(method, path, **kwargs):
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=15, **kwargs)
        if response.ok:
            if response.status_code == 204 or not response.content:
                return None
            return response.json()
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise RuntimeError(f"API error {response.status_code}: {detail}")   
    except requests.RequestException as exc:
        raise RuntimeError(f"Cannot connect to API at {API_URL}. Is FastAPI running? {exc}")