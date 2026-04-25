"""Tests for appointment CRUD and AI appointment chat endpoints"""
import pytest
import requests
import os
import time

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://sales-portal-73.preview.emergentagent.com").rstrip("/")
TOKEN = "test_session_appt_1737000000"
USER_ID = "test-user-appt-1737000000"

HEADERS = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def created_appt_id():
    """Hold an appointment id created during create test"""
    return {"id": None}


# --- Auth check ---
def test_auth_me():
    r = requests.get(f"{BASE_URL}/api/auth/me", headers=HEADERS)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user_id"] == USER_ID


# --- Appointment CRUD ---
def test_get_appointments_initial():
    r = requests.get(f"{BASE_URL}/api/appointments", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), list)


def test_create_appointment(created_appt_id):
    payload = {
        "title": "TEST_Discovery Call",
        "description": "Initial discovery call with prospect",
        "start_time": "2026-01-20T10:00:00",
        "end_time": "2026-01-20T10:30:00",
        "attendees": ["prospect@example.com"],
        "location": "Zoom",
        "status": "scheduled"
    }
    r = requests.post(f"{BASE_URL}/api/appointments", headers=HEADERS, json=payload)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["title"] == payload["title"]
    assert "appointment_id" in data
    assert data["owner_id"] == USER_ID
    assert "_id" not in data
    created_appt_id["id"] = data["appointment_id"]


def test_get_single_appointment(created_appt_id):
    appt_id = created_appt_id["id"]
    assert appt_id, "Need created appointment"
    r = requests.get(f"{BASE_URL}/api/appointments/{appt_id}", headers=HEADERS)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["appointment_id"] == appt_id
    assert data["title"] == "TEST_Discovery Call"


def test_get_nonexistent_appointment():
    r = requests.get(f"{BASE_URL}/api/appointments/appt_doesnotexist", headers=HEADERS)
    assert r.status_code == 404


def test_update_appointment(created_appt_id):
    appt_id = created_appt_id["id"]
    payload = {"title": "TEST_Updated Discovery Call", "location": "Google Meet"}
    r = requests.put(f"{BASE_URL}/api/appointments/{appt_id}", headers=HEADERS, json=payload)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["title"] == "TEST_Updated Discovery Call"
    assert data["location"] == "Google Meet"

    # Verify persistence via GET
    r2 = requests.get(f"{BASE_URL}/api/appointments/{appt_id}", headers=HEADERS)
    assert r2.json()["title"] == "TEST_Updated Discovery Call"


def test_list_appointments_after_create(created_appt_id):
    r = requests.get(f"{BASE_URL}/api/appointments", headers=HEADERS)
    assert r.status_code == 200
    appts = r.json()
    ids = [a["appointment_id"] for a in appts]
    assert created_appt_id["id"] in ids


def test_unauthorized_access():
    r = requests.get(f"{BASE_URL}/api/appointments")
    assert r.status_code == 401


# --- AI Appointment Chat ---
def test_ai_appointment_chat_basic():
    payload = {"message": "Hello, can you help me schedule meetings?"}
    r = requests.post(f"{BASE_URL}/api/ai/appointment-chat", headers=HEADERS, json=payload, timeout=60)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "response" in data
    assert "session_id" in data
    assert isinstance(data["response"], str)
    assert len(data["response"]) > 0


def test_ai_appointment_chat_create():
    """Ask AI to create an appointment - validates GPT-4o integration end-to-end."""
    payload = {
        "message": "Schedule a 30-minute meeting titled 'TEST_AI Demo Call' on January 25 2026 at 3:00 PM UTC. No attendees needed. Confirm and create it."
    }
    r = requests.post(f"{BASE_URL}/api/ai/appointment-chat", headers=HEADERS, json=payload, timeout=90)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "response" in data
    # action_result might be None if AI asks for confirmation; check both possibilities
    if data.get("action_result"):
        assert data["action_result"]["type"] in ("created", "list", "updated", "cancelled")


def test_delete_appointment(created_appt_id):
    appt_id = created_appt_id["id"]
    r = requests.delete(f"{BASE_URL}/api/appointments/{appt_id}", headers=HEADERS)
    assert r.status_code == 200
    # Verify gone
    r2 = requests.get(f"{BASE_URL}/api/appointments/{appt_id}", headers=HEADERS)
    assert r2.status_code == 404


def test_delete_nonexistent_appointment():
    r = requests.delete(f"{BASE_URL}/api/appointments/appt_doesnotexist", headers=HEADERS)
    assert r.status_code == 404


def test_cleanup_test_appointments():
    """Cleanup any TEST_ prefixed appointments left behind by AI."""
    r = requests.get(f"{BASE_URL}/api/appointments", headers=HEADERS)
    if r.status_code == 200:
        for a in r.json():
            if a.get("title", "").startswith("TEST_"):
                requests.delete(f"{BASE_URL}/api/appointments/{a['appointment_id']}", headers=HEADERS)
