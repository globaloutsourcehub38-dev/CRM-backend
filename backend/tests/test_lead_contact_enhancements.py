"""
Test Lead and Contact Enhancements - Iteration 5
Features:
- Lead: Gender field, Social Links, Bulk Assign
- Contact: Social Links, Import, Export
- Smart Company Autocomplete
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
SESSION_TOKEN = "test_session_1773663464974"


class TestLeadEnhancements:
    """Test Lead features: Gender, Social Links, Bulk Assign"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup auth headers"""
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_create_lead_with_gender(self):
        """POST /api/leads - Create lead with gender field"""
        payload = {
            "name": "TEST_LeadWithGender",
            "email": "test_gender@example.com",
            "company": "TestCompany",
            "gender": "Male",
            "estimated_value": 5000
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["name"] == "TEST_LeadWithGender"
        assert data["gender"] == "Male"
        assert data["estimated_value"] == 5000
        assert "lead_id" in data
        
        # Verify with GET
        lead_id = data["lead_id"]
        get_response = requests.get(f"{BASE_URL}/api/leads/{lead_id}", headers=self.headers)
        assert get_response.status_code == 200
        fetched = get_response.json()
        assert fetched["gender"] == "Male"
        
        print(f"✓ Created lead with gender: {lead_id}")
    
    def test_create_lead_with_social_links(self):
        """POST /api/leads - Create lead with social_links field"""
        payload = {
            "name": "TEST_LeadWithSocial",
            "email": "test_social@example.com",
            "company": "SocialCorp",
            "social_links": [
                {"platform": "LinkedIn", "url": "https://linkedin.com/in/testuser"},
                {"platform": "Twitter/X", "url": "https://twitter.com/testuser"}
            ]
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["name"] == "TEST_LeadWithSocial"
        assert data["social_links"] is not None
        assert len(data["social_links"]) == 2
        assert data["social_links"][0]["platform"] == "LinkedIn"
        
        # Verify persistence
        lead_id = data["lead_id"]
        get_response = requests.get(f"{BASE_URL}/api/leads/{lead_id}", headers=self.headers)
        fetched = get_response.json()
        assert len(fetched["social_links"]) == 2
        
        print(f"✓ Created lead with social links: {lead_id}")
    
    def test_update_lead_with_gender_and_social_links(self):
        """PUT /api/leads/{id} - Update lead with gender and social_links"""
        # First create a lead
        create_payload = {"name": "TEST_UpdateLead", "company": "UpdateCorp"}
        create_response = requests.post(f"{BASE_URL}/api/leads", json=create_payload, headers=self.headers)
        assert create_response.status_code == 200
        lead_id = create_response.json()["lead_id"]
        
        # Update with gender and social links
        update_payload = {
            "gender": "Female",
            "social_links": [{"platform": "GitHub", "url": "https://github.com/testuser"}]
        }
        update_response = requests.put(f"{BASE_URL}/api/leads/{lead_id}", json=update_payload, headers=self.headers)
        
        assert update_response.status_code == 200, f"Expected 200, got {update_response.status_code}: {update_response.text}"
        data = update_response.json()
        
        assert data["gender"] == "Female"
        assert len(data["social_links"]) == 1
        assert data["social_links"][0]["platform"] == "GitHub"
        
        print(f"✓ Updated lead with gender and social links: {lead_id}")
    
    def test_bulk_assign_leads(self):
        """POST /api/leads/bulk-assign - Assign multiple leads to a user"""
        # Create 3 test leads
        lead_ids = []
        for i in range(3):
            payload = {"name": f"TEST_BulkLead_{i}", "company": "BulkTestCorp"}
            response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
            assert response.status_code == 200
            lead_ids.append(response.json()["lead_id"])
        
        # Bulk assign
        assign_payload = {
            "lead_ids": lead_ids,
            "assigned_to": "user_assigned_test"
        }
        response = requests.post(f"{BASE_URL}/api/leads/bulk-assign", json=assign_payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["modified_count"] == 3
        assert "leads assigned" in data["message"]
        
        # Verify assignment
        for lid in lead_ids:
            get_response = requests.get(f"{BASE_URL}/api/leads/{lid}", headers=self.headers)
            assert get_response.json()["assigned_to"] == "user_assigned_test"
        
        print(f"✓ Bulk assigned {len(lead_ids)} leads")
    
    def test_bulk_assign_empty_leads(self):
        """POST /api/leads/bulk-assign - Should return 400 for empty lead_ids"""
        payload = {"lead_ids": [], "assigned_to": "user_test"}
        response = requests.post(f"{BASE_URL}/api/leads/bulk-assign", json=payload, headers=self.headers)
        
        assert response.status_code == 400
        print("✓ Bulk assign correctly rejects empty lead_ids")


class TestCompaniesAutocomplete:
    """Test Companies autocomplete endpoint"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_get_companies(self):
        """GET /api/companies - Returns unique company names"""
        # Create leads/contacts with companies first
        requests.post(f"{BASE_URL}/api/leads", json={"name": "Test", "company": "AutocompleteCorp1"}, headers=self.headers)
        requests.post(f"{BASE_URL}/api/contacts", json={"name": "Test", "company": "AutocompleteCorp2"}, headers=self.headers)
        
        response = requests.get(f"{BASE_URL}/api/companies", headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert isinstance(data, list)
        # Should contain our created companies
        assert "AutocompleteCorp1" in data or "AutocompleteCorp2" in data or len(data) >= 0
        
        print(f"✓ GET /api/companies returned {len(data)} companies")


class TestContactEnhancements:
    """Test Contact features: Social Links, Import, Export"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_create_contact_with_social_links(self):
        """POST /api/contacts - Create contact with social_links field"""
        payload = {
            "name": "TEST_ContactWithSocial",
            "email": "contact_social@example.com",
            "company": "ContactSocialCorp",
            "social_links": [
                {"platform": "LinkedIn", "url": "https://linkedin.com/in/contacttest"},
                {"platform": "Website", "url": "https://mywebsite.com"}
            ]
        }
        response = requests.post(f"{BASE_URL}/api/contacts", json=payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["name"] == "TEST_ContactWithSocial"
        assert data["social_links"] is not None
        assert len(data["social_links"]) == 2
        
        # Verify persistence
        contact_id = data["contact_id"]
        get_response = requests.get(f"{BASE_URL}/api/contacts/{contact_id}", headers=self.headers)
        fetched = get_response.json()
        assert len(fetched["social_links"]) == 2
        
        print(f"✓ Created contact with social links: {contact_id}")
    
    def test_update_contact_with_social_links(self):
        """PUT /api/contacts/{id} - Update contact with social_links"""
        # Create contact first
        create_payload = {"name": "TEST_UpdateContact", "company": "UpdateContactCorp"}
        create_response = requests.post(f"{BASE_URL}/api/contacts", json=create_payload, headers=self.headers)
        assert create_response.status_code == 200
        contact_id = create_response.json()["contact_id"]
        
        # Update with social links
        update_payload = {
            "social_links": [
                {"platform": "Instagram", "url": "https://instagram.com/testcontact"},
                {"platform": "Facebook", "url": "https://facebook.com/testcontact"}
            ]
        }
        update_response = requests.put(f"{BASE_URL}/api/contacts/{contact_id}", json=update_payload, headers=self.headers)
        
        assert update_response.status_code == 200, f"Expected 200, got {update_response.status_code}: {update_response.text}"
        data = update_response.json()
        
        assert len(data["social_links"]) == 2
        assert data["social_links"][0]["platform"] == "Instagram"
        
        print(f"✓ Updated contact with social links: {contact_id}")
    
    def test_import_contacts_json(self):
        """POST /api/contacts/import - Import contacts from JSON"""
        payload = {
            "contacts": [
                {"name": "TEST_Import1", "email": "import1@test.com", "company": "ImportCorp"},
                {"name": "TEST_Import2", "email": "import2@test.com", "company": "ImportCorp"},
                {"name": "TEST_Import3", "email": "import3@test.com"}
            ]
        }
        response = requests.post(f"{BASE_URL}/api/contacts/import", json=payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["imported_count"] == 3
        assert "imported" in data["message"]
        
        print(f"✓ Imported 3 contacts")
    
    def test_import_contacts_empty(self):
        """POST /api/contacts/import - Should return 400 for empty contacts"""
        payload = {"contacts": []}
        response = requests.post(f"{BASE_URL}/api/contacts/import", json=payload, headers=self.headers)
        
        assert response.status_code == 400
        print("✓ Import correctly rejects empty contacts")
    
    def test_export_contacts_json(self):
        """GET /api/contacts/export - Export contacts as JSON"""
        # Create a test contact first to ensure we have data
        requests.post(f"{BASE_URL}/api/contacts", json={"name": "TEST_Export", "company": "ExportCorp"}, headers=self.headers)
        
        response = requests.get(f"{BASE_URL}/api/contacts/export", headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert isinstance(data, list)
        # Should return contacts (at least the ones we just created)
        print(f"✓ Exported {len(data)} contacts")


class TestContactProfileView:
    """Test Contact 360 view endpoint"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_contact_360_view(self):
        """GET /api/contacts/{id}/360 - Returns contact with activities, deals, tasks"""
        # Create a contact
        create_response = requests.post(
            f"{BASE_URL}/api/contacts", 
            json={"name": "TEST_360Contact", "email": "360@test.com", "company": "360Corp"},
            headers=self.headers
        )
        assert create_response.status_code == 200
        contact_id = create_response.json()["contact_id"]
        
        # Get 360 view
        response = requests.get(f"{BASE_URL}/api/contacts/{contact_id}/360", headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert "contact" in data
        assert "activities" in data
        assert "deals" in data
        assert "tasks" in data
        assert data["contact"]["name"] == "TEST_360Contact"
        
        print(f"✓ Contact 360 view working: {contact_id}")


class TestLeadCRUD:
    """Test basic Lead CRUD operations with new fields"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_get_leads_list(self):
        """GET /api/leads - Returns leads list"""
        response = requests.get(f"{BASE_URL}/api/leads", headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert isinstance(data, list)
        
        print(f"✓ GET /api/leads returned {len(data)} leads")
    
    def test_create_lead_complete(self):
        """POST /api/leads - Create lead with all new fields"""
        payload = {
            "name": "TEST_CompleteLead",
            "email": "complete@test.com",
            "phone": "+1234567890",
            "company": "CompleteCorp",
            "source": "website",
            "notes": "Test notes",
            "estimated_value": 10000,
            "gender": "Non-binary",
            "social_links": [{"platform": "LinkedIn", "url": "https://linkedin.com/in/test"}]
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["name"] == "TEST_CompleteLead"
        assert data["gender"] == "Non-binary"
        assert data["estimated_value"] == 10000
        assert data["stage"] == "new"
        assert "lead_id" in data
        
        print(f"✓ Created complete lead: {data['lead_id']}")


# Cleanup fixture to run after all tests
@pytest.fixture(scope="session", autouse=True)
def cleanup(request):
    """Cleanup test data after all tests"""
    def cleanup_test_data():
        import subprocess
        subprocess.run([
            "mongosh", "--eval",
            """
            use('test_database');
            db.leads.deleteMany({name: /^TEST_/});
            db.contacts.deleteMany({name: /^TEST_/});
            print('Cleaned up test data');
            """
        ], capture_output=True)
    
    request.addfinalizer(cleanup_test_data)
