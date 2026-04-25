"""Tests for Contacts CRUD endpoints (iteration 10)"""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://sales-portal-73.preview.emergentagent.com").rstrip("/")
TOKEN = "test_session_appt_1737000000"
USER_ID = "test-user-appt-1737000000"
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

_state = {"contact_id": None}


# --- Auth sanity ---
def test_auth_me():
    r = requests.get(f"{BASE_URL}/api/auth/me", headers=HEADERS)
    assert r.status_code == 200, r.text
    assert r.json()["user_id"] == USER_ID


# --- GET list ---
def test_list_contacts():
    r = requests.get(f"{BASE_URL}/api/contacts", headers=HEADERS)
    assert r.status_code == 200, r.text
    data = r.json()
    assert isinstance(data, list)
    if data:
        assert "_id" not in data[0], "MongoDB _id leaked in contacts list"
        assert "contact_id" in data[0]


# --- GET companies (used by Contacts company filter dropdown) ---
def test_list_companies_for_filter():
    r = requests.get(f"{BASE_URL}/api/companies", headers=HEADERS)
    assert r.status_code == 200, r.text
    data = r.json()
    assert isinstance(data, list)
    for c in data:
        # Each company must have a name (used as Select value) and company_id (used as key)
        assert "name" in c and isinstance(c["name"], str) and c["name"].strip() != ""
        assert "company_id" in c
        assert "_id" not in c


# --- POST create ---
def test_create_contact():
    payload = {
        "name": "TEST_Contact_Iter10",
        "email": "test_iter10@example.com",
        "phone": "+15551234567",
        "company": "TEST Co Iter10",
        "position": "QA Engineer",
        "tags": ["test", "iter10"],
        "notes": "Created by iteration 10 test",
    }
    r = requests.post(f"{BASE_URL}/api/contacts", headers=HEADERS, json=payload)
    assert r.status_code in (200, 201), r.text
    data = r.json()
    assert data["name"] == payload["name"]
    assert data["email"] == payload["email"]
    assert data["company"] == payload["company"]
    assert "contact_id" in data
    assert "_id" not in data
    _state["contact_id"] = data["contact_id"]


# --- GET single + persistence verify ---
def test_get_contact_after_create():
    cid = _state["contact_id"]
    assert cid, "create test must run first"
    # The detail endpoint is /api/contacts/{id}/360 (used in profile view) but list also reflects it
    r = requests.get(f"{BASE_URL}/api/contacts", headers=HEADERS)
    assert r.status_code == 200
    found = next((c for c in r.json() if c["contact_id"] == cid), None)
    assert found is not None, "Created contact not in list"
    assert found["name"] == "TEST_Contact_Iter10"


def test_contact_360():
    cid = _state["contact_id"]
    assert cid
    r = requests.get(f"{BASE_URL}/api/contacts/{cid}/360", headers=HEADERS)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "contact" in data
    assert data["contact"]["contact_id"] == cid
    assert "deals" in data and "activities" in data and "tasks" in data


# --- PUT update + persistence verify ---
def test_update_contact():
    cid = _state["contact_id"]
    assert cid
    update = {"position": "Senior QA Engineer", "notes": "updated by test"}
    r = requests.put(f"{BASE_URL}/api/contacts/{cid}", headers=HEADERS, json=update)
    assert r.status_code in (200, 204), r.text

    # Verify persisted
    r2 = requests.get(f"{BASE_URL}/api/contacts", headers=HEADERS)
    found = next((c for c in r2.json() if c["contact_id"] == cid), None)
    assert found is not None
    assert found["position"] == "Senior QA Engineer"


# --- DELETE + verify removed ---
def test_delete_contact():
    cid = _state["contact_id"]
    assert cid
    r = requests.delete(f"{BASE_URL}/api/contacts/{cid}", headers=HEADERS)
    assert r.status_code in (200, 204), r.text

    r2 = requests.get(f"{BASE_URL}/api/contacts", headers=HEADERS)
    assert r2.status_code == 200
    found = next((c for c in r2.json() if c["contact_id"] == cid), None)
    assert found is None, "Contact still present after delete"


# --- Auth required ---
def test_unauthenticated_blocked():
    r = requests.get(f"{BASE_URL}/api/contacts")
    assert r.status_code in (401, 403)


# --- Cleanup any leftover TEST_ contacts ---
def test_zz_cleanup():
    r = requests.get(f"{BASE_URL}/api/contacts", headers=HEADERS)
    if r.status_code != 200:
        return
    for c in r.json():
        if c.get("name", "").startswith("TEST_"):
            requests.delete(f"{BASE_URL}/api/contacts/{c['contact_id']}", headers=HEADERS)
