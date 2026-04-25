"""
Backend API tests for new BizCRM Hub features:
- Workflow Automation (CRUD + templates + toggle + execute)
- Sales & Financial Tracking (invoices, quotes, expenses)
- Unified Inbox (messages)
"""
import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
SESSION_TOKEN = os.environ.get('TEST_SESSION_TOKEN', '')


@pytest.fixture(scope="module")
def api_client():
    """Shared requests session with auth header"""
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "Authorization": f"Bearer {SESSION_TOKEN}"
    })
    return session


class TestWorkflowTemplates:
    """Test GET /api/workflows/templates - returns list of templates"""
    
    def test_get_templates_success(self, api_client):
        """Should return list of workflow templates"""
        response = api_client.get(f"{BASE_URL}/api/workflows/templates")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert isinstance(data, list), "Response should be a list"
        assert len(data) >= 1, "Should have at least one template"
        
        # Validate template structure
        template = data[0]
        assert "template_id" in template
        assert "name" in template
        assert "nodes" in template
        print(f"✓ Found {len(data)} workflow templates")


class TestWorkflowCRUD:
    """Test Workflow CRUD operations"""
    
    created_workflow_id = None
    
    def test_create_workflow(self, api_client):
        """POST /api/workflows - create a new workflow"""
        payload = {
            "name": "TEST_Workflow_Auto",
            "description": "Test workflow for automated testing",
            "nodes": [
                {
                    "node_id": "n_test1",
                    "type": "trigger",
                    "action_type": "new_lead",
                    "label": "New Lead Created",
                    "config": {},
                    "position": {"x": 100, "y": 100}
                },
                {
                    "node_id": "n_test2",
                    "type": "action",
                    "action_type": "send_email",
                    "label": "Send Welcome Email",
                    "config": {"subject": "Welcome!", "body": "Hello {{lead_name}}"},
                    "position": {"x": 100, "y": 250}
                }
            ],
            "connections": [{"from": "n_test1", "to": "n_test2"}],
            "is_active": False
        }
        response = api_client.post(f"{BASE_URL}/api/workflows", json=payload)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "workflow_id" in data
        assert data["name"] == "TEST_Workflow_Auto"
        assert len(data["nodes"]) == 2
        
        TestWorkflowCRUD.created_workflow_id = data["workflow_id"]
        print(f"✓ Created workflow: {data['workflow_id']}")
    
    def test_get_workflows_list(self, api_client):
        """GET /api/workflows - list all workflows"""
        response = api_client.get(f"{BASE_URL}/api/workflows")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert isinstance(data, list)
        # Our created workflow should be in the list
        if TestWorkflowCRUD.created_workflow_id:
            workflow_ids = [w["workflow_id"] for w in data]
            assert TestWorkflowCRUD.created_workflow_id in workflow_ids
        print(f"✓ Found {len(data)} workflows")
    
    def test_update_workflow(self, api_client):
        """PUT /api/workflows/{id} - update workflow"""
        if not TestWorkflowCRUD.created_workflow_id:
            pytest.skip("No workflow created to update")
        
        payload = {
            "name": "TEST_Workflow_Updated",
            "description": "Updated description"
        }
        response = api_client.put(
            f"{BASE_URL}/api/workflows/{TestWorkflowCRUD.created_workflow_id}",
            json=payload
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert data["name"] == "TEST_Workflow_Updated"
        print(f"✓ Updated workflow name to: {data['name']}")
    
    def test_toggle_workflow(self, api_client):
        """POST /api/workflows/{id}/toggle - toggle active state"""
        if not TestWorkflowCRUD.created_workflow_id:
            pytest.skip("No workflow to toggle")
        
        response = api_client.post(
            f"{BASE_URL}/api/workflows/{TestWorkflowCRUD.created_workflow_id}/toggle"
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "is_active" in data
        print(f"✓ Toggled workflow active state to: {data['is_active']}")
    
    def test_execute_workflow(self, api_client):
        """POST /api/workflows/{id}/execute - test execute workflow"""
        if not TestWorkflowCRUD.created_workflow_id:
            pytest.skip("No workflow to execute")
        
        response = api_client.post(
            f"{BASE_URL}/api/workflows/{TestWorkflowCRUD.created_workflow_id}/execute"
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert data.get("status") == "completed" or "execution_id" in data or "message" in data
        print(f"✓ Executed workflow successfully")
    
    def test_delete_workflow(self, api_client):
        """DELETE /api/workflows/{id} - delete workflow"""
        if not TestWorkflowCRUD.created_workflow_id:
            pytest.skip("No workflow to delete")
        
        response = api_client.delete(
            f"{BASE_URL}/api/workflows/{TestWorkflowCRUD.created_workflow_id}"
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "deleted" in data.get("message", "").lower() or "message" in data
        print(f"✓ Deleted workflow")
        
        # Verify deletion
        get_response = api_client.get(
            f"{BASE_URL}/api/workflows/{TestWorkflowCRUD.created_workflow_id}"
        )
        assert get_response.status_code == 404


class TestInvoiceCRUD:
    """Test Invoice CRUD operations"""
    
    created_invoice_id = None
    
    def test_create_invoice(self, api_client):
        """POST /api/invoices - create invoice with items"""
        payload = {
            "items": [
                {
                    "description": "TEST_Service Package A",
                    "quantity": 2,
                    "unit_price": 500.00,
                    "tax_rate": 10
                },
                {
                    "description": "TEST_Consulting Hours",
                    "quantity": 10,
                    "unit_price": 150.00,
                    "tax_rate": 10
                }
            ],
            "notes": "Test invoice for automated testing"
        }
        response = api_client.post(f"{BASE_URL}/api/invoices", json=payload)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "invoice_id" in data
        assert "invoice_number" in data
        assert data["invoice_number"].startswith("INV-")
        assert len(data["items"]) == 2
        assert data["subtotal"] == 2500.00  # (2*500 + 10*150)
        assert data["tax"] == 250.00  # 10% of 2500
        assert data["total"] == 2750.00
        
        TestInvoiceCRUD.created_invoice_id = data["invoice_id"]
        print(f"✓ Created invoice: {data['invoice_number']} - Total: ${data['total']}")
    
    def test_get_invoices_list(self, api_client):
        """GET /api/invoices - list invoices"""
        response = api_client.get(f"{BASE_URL}/api/invoices")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Found {len(data)} invoices")
    
    def test_update_invoice_status(self, api_client):
        """PUT /api/invoices/{id} - update invoice status"""
        if not TestInvoiceCRUD.created_invoice_id:
            pytest.skip("No invoice created to update")
        
        # Update to sent status
        payload = {"status": "sent"}
        response = api_client.put(
            f"{BASE_URL}/api/invoices/{TestInvoiceCRUD.created_invoice_id}",
            json=payload
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert data["status"] == "sent"
        print(f"✓ Updated invoice status to: {data['status']}")
        
        # Now mark as paid
        payload = {"status": "paid"}
        response = api_client.put(
            f"{BASE_URL}/api/invoices/{TestInvoiceCRUD.created_invoice_id}",
            json=payload
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "paid"
        print(f"✓ Updated invoice status to: {data['status']}")
    
    def test_delete_invoice(self, api_client):
        """DELETE /api/invoices/{id} - delete invoice"""
        if not TestInvoiceCRUD.created_invoice_id:
            pytest.skip("No invoice to delete")
        
        response = api_client.delete(
            f"{BASE_URL}/api/invoices/{TestInvoiceCRUD.created_invoice_id}"
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        print(f"✓ Deleted invoice")


class TestQuoteCRUD:
    """Test Quote CRUD operations"""
    
    created_quote_id = None
    
    def test_create_quote(self, api_client):
        """POST /api/quotes - create quote"""
        payload = {
            "items": [
                {
                    "description": "TEST_Enterprise License",
                    "quantity": 1,
                    "unit_price": 10000.00,
                    "tax_rate": 8
                }
            ],
            "valid_until": "2026-06-30",
            "notes": "Test quote for automated testing"
        }
        response = api_client.post(f"{BASE_URL}/api/quotes", json=payload)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "quote_id" in data
        assert "quote_number" in data
        assert data["quote_number"].startswith("QT-")
        assert data["total"] == 10800.00  # 10000 + 8% tax
        
        TestQuoteCRUD.created_quote_id = data["quote_id"]
        print(f"✓ Created quote: {data['quote_number']} - Total: ${data['total']}")
    
    def test_get_quotes_list(self, api_client):
        """GET /api/quotes - list quotes"""
        response = api_client.get(f"{BASE_URL}/api/quotes")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Found {len(data)} quotes")
    
    def test_convert_quote_to_invoice(self, api_client):
        """POST /api/quotes/{id}/convert - convert quote to invoice"""
        if not TestQuoteCRUD.created_quote_id:
            pytest.skip("No quote to convert")
        
        response = api_client.post(
            f"{BASE_URL}/api/quotes/{TestQuoteCRUD.created_quote_id}/convert"
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "invoice_id" in data
        assert "invoice_number" in data
        print(f"✓ Converted quote to invoice: {data['invoice_number']}")
        
        # Verify quote status changed to converted
        quote_response = api_client.get(f"{BASE_URL}/api/quotes")
        quotes = quote_response.json()
        converted_quote = next((q for q in quotes if q["quote_id"] == TestQuoteCRUD.created_quote_id), None)
        if converted_quote:
            assert converted_quote["status"] == "converted"
            print(f"✓ Quote status changed to: converted")


class TestExpenseCRUD:
    """Test Expense CRUD operations"""
    
    created_expense_id = None
    
    def test_create_expense(self, api_client):
        """POST /api/expenses - create expense"""
        payload = {
            "category": "Software",
            "amount": 299.99,
            "description": "TEST_Monthly SaaS subscription",
            "vendor": "Test Vendor Inc",
            "date": "2026-01-15"
        }
        response = api_client.post(f"{BASE_URL}/api/expenses", json=payload)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert "expense_id" in data
        assert data["category"] == "Software"
        assert data["amount"] == 299.99
        
        TestExpenseCRUD.created_expense_id = data["expense_id"]
        print(f"✓ Created expense: ${data['amount']} for {data['category']}")
    
    def test_get_expenses_list(self, api_client):
        """GET /api/expenses - list expenses"""
        response = api_client.get(f"{BASE_URL}/api/expenses")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Found {len(data)} expenses")
    
    def test_delete_expense(self, api_client):
        """DELETE /api/expenses/{id} - delete expense"""
        if not TestExpenseCRUD.created_expense_id:
            pytest.skip("No expense to delete")
        
        response = api_client.delete(
            f"{BASE_URL}/api/expenses/{TestExpenseCRUD.created_expense_id}"
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        print(f"✓ Deleted expense")


class TestFinancialSummary:
    """Test Financial Summary endpoint"""
    
    def test_get_financial_summary(self, api_client):
        """GET /api/financial/summary - get financial overview"""
        response = api_client.get(f"{BASE_URL}/api/financial/summary")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        # Verify summary structure
        expected_fields = [
            "total_invoiced", "paid", "outstanding", "draft_value",
            "total_expenses", "net_income", "invoice_count", "expense_count"
        ]
        for field in expected_fields:
            assert field in data, f"Missing field: {field}"
        
        print(f"✓ Financial summary: Revenue=${data['paid']}, Expenses=${data['total_expenses']}, Net=${data['net_income']}")


class TestUnifiedInbox:
    """Test Unified Inbox endpoints"""
    
    def test_get_inbox_messages(self, api_client):
        """GET /api/inbox/messages - get inbox messages"""
        response = api_client.get(f"{BASE_URL}/api/inbox/messages")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Found {len(data)} inbox messages")
    
    def test_get_inbox_with_channel_filter(self, api_client):
        """GET /api/inbox/messages?channel=email - filter by channel"""
        response = api_client.get(f"{BASE_URL}/api/inbox/messages?channel=email")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Email inbox filter works")


class TestCleanup:
    """Clean up test data"""
    
    def test_cleanup_test_invoices(self, api_client):
        """Remove test invoices"""
        response = api_client.get(f"{BASE_URL}/api/invoices")
        if response.status_code == 200:
            invoices = response.json()
            for inv in invoices:
                if "TEST_" in str(inv.get("notes", "")):
                    api_client.delete(f"{BASE_URL}/api/invoices/{inv['invoice_id']}")
        print("✓ Cleaned up test invoices")
    
    def test_cleanup_test_quotes(self, api_client):
        """Remove test quotes"""
        response = api_client.get(f"{BASE_URL}/api/quotes")
        if response.status_code == 200:
            quotes = response.json()
            for qt in quotes:
                if "TEST_" in str(qt.get("notes", "")):
                    # Note: No delete endpoint for quotes, but converted ones are fine
                    pass
        print("✓ Cleaned up test quotes")
    
    def test_cleanup_test_workflows(self, api_client):
        """Remove test workflows"""
        response = api_client.get(f"{BASE_URL}/api/workflows")
        if response.status_code == 200:
            workflows = response.json()
            for wf in workflows:
                if "TEST_" in wf.get("name", ""):
                    api_client.delete(f"{BASE_URL}/api/workflows/{wf['workflow_id']}")
        print("✓ Cleaned up test workflows")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
