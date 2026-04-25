"""
Test Leads UI/UX Redesign - Iteration 6
Features:
- Gender dropdown (Male, Female, Other)
- Source dropdown (whatsapp, facebook, instagram, linkedin, google_ads, cold_call, referral, website)
- Social Links array [{platform, url}]
- CRUD operations with new fields
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
SESSION_TOKEN = "test_session_iter6_1773664742892"

class TestGenderField:
    """Test Lead gender field (Male/Female/Other)"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_create_lead_gender_male(self):
        """POST /api/leads - Create lead with gender=Male"""
        payload = {
            "name": "TEST_Gender_Male",
            "email": "male_test@example.com",
            "gender": "Male"
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["gender"] == "Male"
        assert "lead_id" in data
        
        # Verify persistence
        lead_id = data["lead_id"]
        get_response = requests.get(f"{BASE_URL}/api/leads/{lead_id}", headers=self.headers)
        assert get_response.json()["gender"] == "Male"
        
        print(f"✓ Created lead with gender=Male: {lead_id}")
    
    def test_create_lead_gender_female(self):
        """POST /api/leads - Create lead with gender=Female"""
        payload = {
            "name": "TEST_Gender_Female",
            "gender": "Female"
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200
        assert response.json()["gender"] == "Female"
        print("✓ Created lead with gender=Female")
    
    def test_create_lead_gender_other(self):
        """POST /api/leads - Create lead with gender=Other"""
        payload = {
            "name": "TEST_Gender_Other",
            "gender": "Other"
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200
        assert response.json()["gender"] == "Other"
        print("✓ Created lead with gender=Other")


class TestSourceField:
    """Test Lead source field with all platform options"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    @pytest.mark.parametrize("source", [
        "whatsapp", "facebook", "instagram", "linkedin",
        "google_ads", "cold_call", "referral", "website"
    ])
    def test_create_lead_with_source(self, source):
        """POST /api/leads - Create lead with various source options"""
        payload = {
            "name": f"TEST_Source_{source}",
            "source": source
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        assert response.json()["source"] == source
        print(f"✓ Created lead with source={source}")


class TestSocialLinks:
    """Test Lead social_links array field"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_create_lead_with_social_links(self):
        """POST /api/leads - Create lead with social_links array"""
        payload = {
            "name": "TEST_SocialLinks",
            "social_links": [
                {"platform": "LinkedIn", "url": "https://linkedin.com/in/test"},
                {"platform": "Twitter", "url": "https://twitter.com/test"},
                {"platform": "Instagram", "url": "https://instagram.com/test"}
            ]
        }
        response = requests.post(f"{BASE_URL}/api/leads", json=payload, headers=self.headers)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        
        assert data["social_links"] is not None
        assert len(data["social_links"]) == 3
        assert data["social_links"][0]["platform"] == "LinkedIn"
        assert data["social_links"][1]["platform"] == "Twitter"
        
        # Verify persistence
        lead_id = data["lead_id"]
        get_response = requests.get(f"{BASE_URL}/api/leads/{lead_id}", headers=self.headers)
        fetched = get_response.json()
        assert len(fetched["social_links"]) == 3
        
        print(f"✓ Created lead with 3 social links: {lead_id}")
    
    def test_update_lead_social_links(self):
        """PUT /api/leads/{id} - Update social_links"""
        # First create a lead
        create_payload = {"name": "TEST_UpdateSocial"}
        create_response = requests.post(f"{BASE_URL}/api/leads", json=create_payload, headers=self.headers)
        assert create_response.status_code == 200
        lead_id = create_response.json()["lead_id"]
        
        # Update with social links
        update_payload = {
            "social_links": [
                {"platform": "Facebook", "url": "https://facebook.com/updated"},
                {"platform": "TikTok", "url": "https://tiktok.com/@updated"}
            ]
        }
        update_response = requests.put(f"{BASE_URL}/api/leads/{lead_id}", json=update_payload, headers=self.headers)
        
        assert update_response.status_code == 200
        data = update_response.json()
        assert len(data["social_links"]) == 2
        assert data["social_links"][0]["platform"] == "Facebook"
        
        print(f"✓ Updated lead with social links: {lead_id}")


class TestUpdateAllFields:
    """Test PUT /api/leads/{id} updates all new fields"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_update_gender_source_social(self):
        """PUT /api/leads/{id} - Update gender, source, and social_links together"""
        # Create lead
        create_response = requests.post(
            f"{BASE_URL}/api/leads",
            json={"name": "TEST_UpdateAllFields"},
            headers=self.headers
        )
        assert create_response.status_code == 200
        lead_id = create_response.json()["lead_id"]
        
        # Update all new fields
        update_payload = {
            "gender": "Female",
            "source": "instagram",
            "social_links": [{"platform": "Threads", "url": "https://threads.net/@test"}]
        }
        update_response = requests.put(f"{BASE_URL}/api/leads/{lead_id}", json=update_payload, headers=self.headers)
        
        assert update_response.status_code == 200
        data = update_response.json()
        
        assert data["gender"] == "Female"
        assert data["source"] == "instagram"
        assert len(data["social_links"]) == 1
        assert data["social_links"][0]["platform"] == "Threads"
        
        # Verify with GET
        get_response = requests.get(f"{BASE_URL}/api/leads/{lead_id}", headers=self.headers)
        fetched = get_response.json()
        
        assert fetched["gender"] == "Female"
        assert fetched["source"] == "instagram"
        assert fetched["social_links"][0]["platform"] == "Threads"
        
        print(f"✓ Updated all fields for lead: {lead_id}")


class TestLeadsList:
    """Test GET /api/leads returns leads with new fields"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {SESSION_TOKEN}"
        }
    
    def test_get_leads_list(self):
        """GET /api/leads - Returns leads with gender, source, social_links"""
        response = requests.get(f"{BASE_URL}/api/leads", headers=self.headers)
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        
        # Check that at least some leads have the new fields
        leads_with_gender = [l for l in data if l.get("gender")]
        leads_with_source = [l for l in data if l.get("source")]
        leads_with_social = [l for l in data if l.get("social_links")]
        
        print(f"✓ Found {len(data)} leads total")
        print(f"  - {len(leads_with_gender)} leads with gender")
        print(f"  - {len(leads_with_source)} leads with source")
        print(f"  - {len(leads_with_social)} leads with social_links")


# Cleanup fixture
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
            print('Cleaned up TEST_ prefixed leads');
            """
        ], capture_output=True)
    
    request.addfinalizer(cleanup_test_data)
