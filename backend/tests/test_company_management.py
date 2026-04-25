"""
Test Company Management Features (Iteration 8)
- Company CRUD endpoints
- Company import/export
- Leads import/export
- Company names autocomplete
"""
import pytest
import requests
import os
import json

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
SESSION_TOKEN = "test_session_1776853390234"

@pytest.fixture
def api_client():
    """Shared requests session with auth"""
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "Authorization": f"Bearer {SESSION_TOKEN}"
    })
    return session


class TestCompanyCRUD:
    """Company CRUD endpoint tests"""
    
    def test_create_company_basic(self, api_client):
        """POST /api/companies - create company with basic fields"""
        payload = {
            "name": "TEST_Acme Corporation",
            "industry": "Technology",
            "website": "https://acme.example.com",
            "phone": "+1-555-0100",
            "email": "contact@acme.example.com",
            "status": "active"
        }
        response = api_client.post(f"{BASE_URL}/api/companies", json=payload)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        # Verify response structure
        assert "company_id" in data, "Response should contain company_id"
        assert data["name"] == payload["name"]
        assert data["industry"] == payload["industry"]
        assert data["website"] == payload["website"]
        assert data["phone"] == payload["phone"]
        assert data["email"] == payload["email"]
        assert data["status"] == payload["status"]
        assert "created_at" in data
        assert "updated_at" in data
        
        # Store for cleanup
        self.__class__.created_company_id = data["company_id"]
        print(f"✓ Created company: {data['company_id']}")
    
    def test_create_company_with_social_links(self, api_client):
        """POST /api/companies - create company with social_links and additional_features"""
        payload = {
            "name": "TEST_Social Corp",
            "industry": "Marketing",
            "social_links": [
                {"platform": "LinkedIn", "url": "https://linkedin.com/company/socialcorp"},
                {"platform": "Twitter", "url": "https://twitter.com/socialcorp"}
            ],
            "additional_features": "Premium support, 24/7 availability",
            "status": "partner"
        }
        response = api_client.post(f"{BASE_URL}/api/companies", json=payload)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["name"] == payload["name"]
        assert data["social_links"] == payload["social_links"]
        assert data["additional_features"] == payload["additional_features"]
        assert data["status"] == "partner"
        
        self.__class__.social_company_id = data["company_id"]
        print(f"✓ Created company with social links: {data['company_id']}")
    
    def test_get_companies_list(self, api_client):
        """GET /api/companies - list all companies"""
        response = api_client.get(f"{BASE_URL}/api/companies")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert isinstance(data, list), "Response should be a list"
        # Should have at least the companies we created
        test_companies = [c for c in data if c.get("name", "").startswith("TEST_")]
        assert len(test_companies) >= 2, f"Expected at least 2 test companies, found {len(test_companies)}"
        
        # Verify company structure
        if data:
            company = data[0]
            assert "company_id" in company
            assert "name" in company
            assert "status" in company
        
        print(f"✓ Listed {len(data)} companies")
    
    def test_get_company_names_autocomplete(self, api_client):
        """GET /api/companies/names - get company names for autocomplete"""
        response = api_client.get(f"{BASE_URL}/api/companies/names")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert isinstance(data, list), "Response should be a list of names"
        # Should contain our test companies
        assert any("TEST_Acme" in name for name in data), "Should contain TEST_Acme company"
        
        # Names should be strings
        for name in data:
            assert isinstance(name, str), f"Each name should be a string, got {type(name)}"
        
        print(f"✓ Got {len(data)} company names for autocomplete")
    
    def test_get_single_company(self, api_client):
        """GET /api/companies/{id} - get single company"""
        company_id = getattr(self.__class__, 'created_company_id', None)
        if not company_id:
            pytest.skip("No company created in previous test")
        
        response = api_client.get(f"{BASE_URL}/api/companies/{company_id}")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["company_id"] == company_id
        assert data["name"] == "TEST_Acme Corporation"
        assert data["industry"] == "Technology"
        
        print(f"✓ Retrieved company: {company_id}")
    
    def test_update_company(self, api_client):
        """PUT /api/companies/{id} - update company"""
        company_id = getattr(self.__class__, 'created_company_id', None)
        if not company_id:
            pytest.skip("No company created in previous test")
        
        update_payload = {
            "industry": "Healthcare",
            "status": "inactive",
            "phone": "+1-555-0200"
        }
        response = api_client.put(f"{BASE_URL}/api/companies/{company_id}", json=update_payload)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["industry"] == "Healthcare"
        assert data["status"] == "inactive"
        assert data["phone"] == "+1-555-0200"
        # Name should remain unchanged
        assert data["name"] == "TEST_Acme Corporation"
        
        # Verify persistence with GET
        get_response = api_client.get(f"{BASE_URL}/api/companies/{company_id}")
        assert get_response.status_code == 200
        fetched = get_response.json()
        assert fetched["industry"] == "Healthcare"
        
        print(f"✓ Updated company: {company_id}")
    
    def test_delete_company(self, api_client):
        """DELETE /api/companies/{id} - delete company"""
        # Create a company to delete
        create_response = api_client.post(f"{BASE_URL}/api/companies", json={
            "name": "TEST_ToDelete Corp",
            "status": "prospect"
        })
        assert create_response.status_code == 200
        company_id = create_response.json()["company_id"]
        
        # Delete it
        delete_response = api_client.delete(f"{BASE_URL}/api/companies/{company_id}")
        assert delete_response.status_code == 200, f"Expected 200, got {delete_response.status_code}: {delete_response.text}"
        
        # Verify it's gone
        get_response = api_client.get(f"{BASE_URL}/api/companies/{company_id}")
        assert get_response.status_code == 404, "Deleted company should return 404"
        
        print(f"✓ Deleted company: {company_id}")
    
    def test_get_nonexistent_company(self, api_client):
        """GET /api/companies/{id} - 404 for nonexistent company"""
        response = api_client.get(f"{BASE_URL}/api/companies/nonexistent_id_12345")
        assert response.status_code == 404
        print("✓ Nonexistent company returns 404")


class TestCompanyImportExport:
    """Company import/export endpoint tests"""
    
    def test_import_companies_json(self, api_client):
        """POST /api/companies/import - import companies from JSON"""
        payload = {
            "companies": [
                {"name": "TEST_Import Corp 1", "industry": "Finance", "status": "active"},
                {"name": "TEST_Import Corp 2", "industry": "Retail", "website": "https://import2.example.com"},
                {"name": "TEST_Import Corp 3", "phone": "+1-555-0300"}
            ]
        }
        response = api_client.post(f"{BASE_URL}/api/companies/import", json=payload)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert "imported_count" in data
        assert data["imported_count"] == 3
        assert "message" in data
        
        print(f"✓ Imported {data['imported_count']} companies")
    
    def test_import_companies_empty(self, api_client):
        """POST /api/companies/import - error on empty companies"""
        response = api_client.post(f"{BASE_URL}/api/companies/import", json={"companies": []})
        assert response.status_code == 400, f"Expected 400 for empty import, got {response.status_code}"
        print("✓ Empty import returns 400")
    
    def test_export_companies(self, api_client):
        """GET /api/companies/export/all - export companies as JSON"""
        response = api_client.get(f"{BASE_URL}/api/companies/export/all")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert isinstance(data, list), "Export should return a list"
        
        # Should contain our imported companies
        test_companies = [c for c in data if c.get("name", "").startswith("TEST_Import")]
        assert len(test_companies) >= 3, f"Expected at least 3 imported test companies, found {len(test_companies)}"
        
        # Verify structure
        if data:
            company = data[0]
            assert "company_id" in company
            assert "name" in company
        
        print(f"✓ Exported {len(data)} companies")


class TestLeadsImportExport:
    """Leads import/export endpoint tests"""
    
    def test_import_leads_json(self, api_client):
        """POST /api/leads/import - import leads from JSON"""
        payload = {
            "leads": [
                {"name": "TEST_Import Lead 1", "email": "lead1@example.com", "company": "TEST_Acme Corporation", "stage": "new"},
                {"name": "TEST_Import Lead 2", "phone": "+1-555-0400", "source": "linkedin"},
                {"name": "TEST_Import Lead 3", "estimated_value": 5000, "gender": "Female"}
            ]
        }
        response = api_client.post(f"{BASE_URL}/api/leads/import", json=payload)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert "imported_count" in data
        assert data["imported_count"] == 3
        
        print(f"✓ Imported {data['imported_count']} leads")
    
    def test_import_leads_empty(self, api_client):
        """POST /api/leads/import - error on empty leads"""
        response = api_client.post(f"{BASE_URL}/api/leads/import", json={"leads": []})
        assert response.status_code == 400, f"Expected 400 for empty import, got {response.status_code}"
        print("✓ Empty leads import returns 400")
    
    def test_export_leads(self, api_client):
        """GET /api/leads/export - export leads as JSON"""
        response = api_client.get(f"{BASE_URL}/api/leads/export")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert isinstance(data, list), "Export should return a list"
        
        # Should contain our imported leads
        test_leads = [l for l in data if l.get("name", "").startswith("TEST_Import Lead")]
        assert len(test_leads) >= 3, f"Expected at least 3 imported test leads, found {len(test_leads)}"
        
        print(f"✓ Exported {len(data)} leads")


class TestCompanyStatusOptions:
    """Test all company status options"""
    
    @pytest.mark.parametrize("status", ["active", "inactive", "prospect", "partner"])
    def test_create_company_with_status(self, api_client, status):
        """POST /api/companies - create company with each status option"""
        payload = {
            "name": f"TEST_Status_{status}_Corp",
            "status": status
        }
        response = api_client.post(f"{BASE_URL}/api/companies", json=payload)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert data["status"] == status
        
        print(f"✓ Created company with status: {status}")


class TestCleanup:
    """Cleanup test data"""
    
    def test_cleanup_test_companies(self, api_client):
        """Delete all TEST_ prefixed companies"""
        # Get all companies
        response = api_client.get(f"{BASE_URL}/api/companies")
        if response.status_code == 200:
            companies = response.json()
            deleted = 0
            for company in companies:
                if company.get("name", "").startswith("TEST_"):
                    del_response = api_client.delete(f"{BASE_URL}/api/companies/{company['company_id']}")
                    if del_response.status_code == 200:
                        deleted += 1
            print(f"✓ Cleaned up {deleted} test companies")
    
    def test_cleanup_test_leads(self, api_client):
        """Delete all TEST_ prefixed leads"""
        response = api_client.get(f"{BASE_URL}/api/leads")
        if response.status_code == 200:
            leads = response.json()
            deleted = 0
            for lead in leads:
                if lead.get("name", "").startswith("TEST_"):
                    del_response = api_client.delete(f"{BASE_URL}/api/leads/{lead['lead_id']}")
                    if del_response.status_code == 200:
                        deleted += 1
            print(f"✓ Cleaned up {deleted} test leads")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
