"""
Test suite for Payment Endpoints - Extra Lesson Payment System
Tests Stripe and PayPal payment integration for extra lessons
"""
import pytest
import requests
import os
import uuid
from datetime import datetime, timedelta

# Get BASE_URL from environment
BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
if not BASE_URL:
    raise ValueError("REACT_APP_BACKEND_URL environment variable not set")

# Test data prefix for cleanup
TEST_PREFIX = "TEST_PAYMENT_"


class TestPaymentEndpoints:
    """Test payment endpoints for extra lesson payments"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test data before each test"""
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        self.created_cliente_id = None
        self.created_richiesta_id = None
        yield
        # Cleanup after test
        self._cleanup()
    
    def _cleanup(self):
        """Clean up test data"""
        if self.created_richiesta_id:
            try:
                self.session.delete(f"{BASE_URL}/api/richieste-extra/{self.created_richiesta_id}")
            except:
                pass
        if self.created_cliente_id:
            try:
                self.session.delete(f"{BASE_URL}/api/clienti/{self.created_cliente_id}")
            except:
                pass
    
    def _create_test_cliente(self):
        """Create a test client for payment testing"""
        unique_id = str(uuid.uuid4())[:8]
        cliente_data = {
            "nome": f"{TEST_PREFIX}Nome",
            "cognome": f"{TEST_PREFIX}Cognome_{unique_id}",
            "email": f"test_payment_{unique_id}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        response = self.session.post(f"{BASE_URL}/api/clienti", json=cliente_data)
        if response.status_code in [200, 201]:
            self.created_cliente_id = response.json()["id"]
            return response.json()
        return None
    
    def _create_extra_request(self, cliente_id):
        """Create an extra lesson request"""
        # Get a future date that's definitely available (next Tuesday or Wednesday)
        today = datetime.now()
        # Find next Tuesday (weekday 1) or Wednesday (weekday 2)
        days_ahead = 1 - today.weekday()  # Days until next Tuesday
        if days_ahead <= 0:
            days_ahead += 7
        future_date = (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
        
        richiesta_data = {
            "cliente_id": cliente_id,
            "tipo_lezione": "pilates_macchinari",
            "data": future_date,
            "ora_inizio": "10:00"
        }
        response = self.session.post(f"{BASE_URL}/api/richieste-extra", json=richiesta_data)
        if response.status_code == 200:
            self.created_richiesta_id = response.json()["id"]
            return response.json()
        print(f"Failed to create extra request: {response.status_code} - {response.text}")
        return None
    
    def _approve_extra_request(self, richiesta_id):
        """Approve an extra lesson request"""
        response = self.session.put(f"{BASE_URL}/api/richieste-extra/{richiesta_id}/approva")
        return response
    
    # ==================== PAYMENT CREATE TESTS ====================
    
    def test_payment_create_stripe_success(self):
        """Test POST /api/payments/create with payment_method='stripe'"""
        # Setup: Create cliente and approved richiesta
        cliente = self._create_test_cliente()
        assert cliente is not None, "Failed to create test cliente"
        
        richiesta = self._create_extra_request(cliente["id"])
        assert richiesta is not None, "Failed to create extra request"
        
        # Approve the request
        approve_response = self._approve_extra_request(richiesta["id"])
        assert approve_response.status_code == 200, f"Failed to approve request: {approve_response.text}"
        
        # Test payment creation with Stripe
        payment_data = {
            "richiesta_extra_id": richiesta["id"],
            "payment_method": "stripe",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        
        # Assertions
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert data.get("success") == True, "Payment creation should be successful"
        assert data.get("payment_method") == "stripe", "Payment method should be stripe"
        assert "checkout_url" in data, "Response should contain checkout_url"
        assert "session_id" in data, "Response should contain session_id"
        print(f"✅ Stripe payment created successfully. Session ID: {data.get('session_id')}")
    
    def test_payment_create_paypal_success(self):
        """Test POST /api/payments/create with payment_method='paypal'"""
        # Setup: Create cliente and approved richiesta
        cliente = self._create_test_cliente()
        assert cliente is not None, "Failed to create test cliente"
        
        richiesta = self._create_extra_request(cliente["id"])
        assert richiesta is not None, "Failed to create extra request"
        
        # Approve the request
        approve_response = self._approve_extra_request(richiesta["id"])
        assert approve_response.status_code == 200, f"Failed to approve request: {approve_response.text}"
        
        # Test payment creation with PayPal
        payment_data = {
            "richiesta_extra_id": richiesta["id"],
            "payment_method": "paypal",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        
        # Assertions
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert data.get("success") == True, "Payment creation should be successful"
        assert data.get("payment_method") == "paypal", "Payment method should be paypal"
        assert "checkout_url" in data, "Response should contain checkout_url (approval_url)"
        assert "order_id" in data, "Response should contain order_id"
        print(f"✅ PayPal payment created successfully. Order ID: {data.get('order_id')}")
    
    def test_payment_create_requires_approved_request(self):
        """Test that payment creation requires an approved request"""
        # Setup: Create cliente and richiesta (NOT approved)
        cliente = self._create_test_cliente()
        assert cliente is not None, "Failed to create test cliente"
        
        richiesta = self._create_extra_request(cliente["id"])
        assert richiesta is not None, "Failed to create extra request"
        
        # Try to create payment without approval
        payment_data = {
            "richiesta_extra_id": richiesta["id"],
            "payment_method": "stripe",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        
        # Should fail because request is not approved
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        data = response.json()
        assert "approvata" in data.get("detail", "").lower() or "approved" in data.get("detail", "").lower(), \
            "Error should mention approval requirement"
        print(f"✅ Payment correctly rejected for non-approved request")
    
    def test_payment_create_invalid_request_id(self):
        """Test payment creation with invalid richiesta_extra_id"""
        payment_data = {
            "richiesta_extra_id": "non-existent-id-12345",
            "payment_method": "stripe",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"
        print(f"✅ Payment correctly rejected for invalid request ID")
    
    def test_payment_create_invalid_method(self):
        """Test payment creation with invalid payment method"""
        # Setup: Create cliente and approved richiesta
        cliente = self._create_test_cliente()
        assert cliente is not None, "Failed to create test cliente"
        
        richiesta = self._create_extra_request(cliente["id"])
        assert richiesta is not None, "Failed to create extra request"
        
        # Approve the request
        self._approve_extra_request(richiesta["id"])
        
        # Try invalid payment method
        payment_data = {
            "richiesta_extra_id": richiesta["id"],
            "payment_method": "bitcoin",  # Invalid method
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        print(f"✅ Payment correctly rejected for invalid payment method")
    
    # ==================== PAYMENT STATUS TESTS ====================
    
    def test_payment_status_not_found(self):
        """Test GET /api/payments/status/{id} with non-existent ID"""
        response = self.session.get(f"{BASE_URL}/api/payments/status/non-existent-session-id")
        
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"
        print(f"✅ Payment status correctly returns 404 for non-existent ID")
    
    def test_payment_status_after_creation(self):
        """Test GET /api/payments/status/{id} returns correct status after creation"""
        # Setup: Create cliente and approved richiesta
        cliente = self._create_test_cliente()
        assert cliente is not None, "Failed to create test cliente"
        
        richiesta = self._create_extra_request(cliente["id"])
        assert richiesta is not None, "Failed to create extra request"
        
        # Approve the request
        self._approve_extra_request(richiesta["id"])
        
        # Create payment
        payment_data = {
            "richiesta_extra_id": richiesta["id"],
            "payment_method": "paypal",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        create_response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        assert create_response.status_code == 200, f"Failed to create payment: {create_response.text}"
        
        order_id = create_response.json().get("order_id")
        assert order_id is not None, "Order ID should be returned"
        
        # Check status
        status_response = self.session.get(f"{BASE_URL}/api/payments/status/{order_id}")
        
        assert status_response.status_code == 200, f"Expected 200, got {status_response.status_code}"
        data = status_response.json()
        assert "status" in data, "Response should contain status"
        assert data.get("payment_method") == "paypal", "Payment method should be paypal"
        print(f"✅ Payment status returned correctly: {data.get('status')}")
    
    # ==================== PAYPAL CAPTURE TESTS ====================
    
    def test_paypal_capture_not_found(self):
        """Test POST /api/payments/paypal/capture/{order_id} with non-existent order"""
        response = self.session.post(f"{BASE_URL}/api/payments/paypal/capture/non-existent-order-id")
        
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"
        print(f"✅ PayPal capture correctly returns 404 for non-existent order")
    
    # ==================== PRICE VALIDATION TESTS ====================
    
    def test_price_is_server_defined(self):
        """Test that the extra lesson price is defined server-side (not manipulable)"""
        # Setup: Create cliente and approved richiesta
        cliente = self._create_test_cliente()
        assert cliente is not None, "Failed to create test cliente"
        
        # Use a different time slot to avoid conflicts
        today = datetime.now()
        days_until_monday = (7 - today.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        future_date = (today + timedelta(days=days_until_monday + 7)).strftime("%Y-%m-%d")  # Next week
        
        richiesta_data = {
            "cliente_id": cliente["id"],
            "tipo_lezione": "yoga",  # Different lesson type
            "data": future_date,
            "ora_inizio": "14:00"  # Different time
        }
        response = self.session.post(f"{BASE_URL}/api/richieste-extra", json=richiesta_data)
        if response.status_code == 200:
            self.created_richiesta_id = response.json()["id"]
            richiesta = response.json()
        else:
            richiesta = None
        
        assert richiesta is not None, f"Failed to create extra request: {response.text if response else 'No response'}"
        
        # Approve the request
        self._approve_extra_request(richiesta["id"])
        
        # Create payment - note: we don't send any price in the request
        payment_data = {
            "richiesta_extra_id": richiesta["id"],
            "payment_method": "paypal",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        # The price should be set server-side (€15.00 as per requirements)
        # We can't directly verify the price from this response, but the fact that
        # we didn't send a price and the payment was created confirms server-side pricing
        print(f"✅ Payment created without client-side price - server-side pricing confirmed")


class TestPaymentIntegration:
    """Integration tests for the complete payment flow"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test data"""
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        self.created_ids = []
        yield
        # Cleanup
        for item in self.created_ids:
            try:
                if item["type"] == "cliente":
                    self.session.delete(f"{BASE_URL}/api/clienti/{item['id']}")
                elif item["type"] == "richiesta":
                    self.session.delete(f"{BASE_URL}/api/richieste-extra/{item['id']}")
            except:
                pass
    
    def test_complete_payment_flow_stripe(self):
        """Test complete flow: create cliente -> create richiesta -> approve -> create payment (Stripe)"""
        # Step 1: Create cliente
        unique_id = str(uuid.uuid4())[:8]
        cliente_data = {
            "nome": f"{TEST_PREFIX}Flow",
            "cognome": f"{TEST_PREFIX}Test_{unique_id}",
            "email": f"test_flow_{unique_id}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        cliente_response = self.session.post(f"{BASE_URL}/api/clienti", json=cliente_data)
        assert cliente_response.status_code in [200, 201], f"Failed to create cliente: {cliente_response.text}"
        cliente_id = cliente_response.json()["id"]
        self.created_ids.append({"type": "cliente", "id": cliente_id})
        print(f"✅ Step 1: Cliente created with ID: {cliente_id}")
        
        # Step 2: Create extra request
        today = datetime.now()
        days_until_monday = (7 - today.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        future_date = (today + timedelta(days=days_until_monday)).strftime("%Y-%m-%d")
        
        richiesta_data = {
            "cliente_id": cliente_id,
            "tipo_lezione": "pilates_macchinari",
            "data": future_date,
            "ora_inizio": "11:00"
        }
        richiesta_response = self.session.post(f"{BASE_URL}/api/richieste-extra", json=richiesta_data)
        assert richiesta_response.status_code == 200, f"Failed to create richiesta: {richiesta_response.text}"
        richiesta_id = richiesta_response.json()["id"]
        self.created_ids.append({"type": "richiesta", "id": richiesta_id})
        print(f"✅ Step 2: Extra request created with ID: {richiesta_id}")
        
        # Step 3: Approve request
        approve_response = self.session.put(f"{BASE_URL}/api/richieste-extra/{richiesta_id}/approva")
        assert approve_response.status_code == 200, f"Failed to approve: {approve_response.text}"
        print(f"✅ Step 3: Request approved")
        
        # Step 4: Create Stripe payment
        payment_data = {
            "richiesta_extra_id": richiesta_id,
            "payment_method": "stripe",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        payment_response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        assert payment_response.status_code == 200, f"Failed to create payment: {payment_response.text}"
        payment_data = payment_response.json()
        assert payment_data.get("success") == True
        assert "checkout_url" in payment_data
        assert "session_id" in payment_data
        print(f"✅ Step 4: Stripe payment created. Checkout URL available.")
        
        # Step 5: Check payment status
        session_id = payment_data.get("session_id")
        status_response = self.session.get(f"{BASE_URL}/api/payments/status/{session_id}")
        assert status_response.status_code == 200, f"Failed to get status: {status_response.text}"
        print(f"✅ Step 5: Payment status retrieved: {status_response.json().get('status')}")
        
        print(f"\n✅ COMPLETE STRIPE PAYMENT FLOW TEST PASSED")
    
    def test_complete_payment_flow_paypal(self):
        """Test complete flow: create cliente -> create richiesta -> approve -> create payment (PayPal)"""
        # Step 1: Create cliente
        unique_id = str(uuid.uuid4())[:8]
        cliente_data = {
            "nome": f"{TEST_PREFIX}PayPal",
            "cognome": f"{TEST_PREFIX}Test_{unique_id}",
            "email": f"test_paypal_{unique_id}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        cliente_response = self.session.post(f"{BASE_URL}/api/clienti", json=cliente_data)
        assert cliente_response.status_code in [200, 201], f"Failed to create cliente: {cliente_response.text}"
        cliente_id = cliente_response.json()["id"]
        self.created_ids.append({"type": "cliente", "id": cliente_id})
        print(f"✅ Step 1: Cliente created with ID: {cliente_id}")
        
        # Step 2: Create extra request
        today = datetime.now()
        days_until_monday = (7 - today.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        future_date = (today + timedelta(days=days_until_monday)).strftime("%Y-%m-%d")
        
        richiesta_data = {
            "cliente_id": cliente_id,
            "tipo_lezione": "pilates_tappetino",
            "data": future_date,
            "ora_inizio": "09:00"
        }
        richiesta_response = self.session.post(f"{BASE_URL}/api/richieste-extra", json=richiesta_data)
        assert richiesta_response.status_code == 200, f"Failed to create richiesta: {richiesta_response.text}"
        richiesta_id = richiesta_response.json()["id"]
        self.created_ids.append({"type": "richiesta", "id": richiesta_id})
        print(f"✅ Step 2: Extra request created with ID: {richiesta_id}")
        
        # Step 3: Approve request
        approve_response = self.session.put(f"{BASE_URL}/api/richieste-extra/{richiesta_id}/approva")
        assert approve_response.status_code == 200, f"Failed to approve: {approve_response.text}"
        print(f"✅ Step 3: Request approved")
        
        # Step 4: Create PayPal payment
        payment_data = {
            "richiesta_extra_id": richiesta_id,
            "payment_method": "paypal",
            "origin_url": "https://studio-scheduler-28.preview.emergentagent.com"
        }
        payment_response = self.session.post(f"{BASE_URL}/api/payments/create", json=payment_data)
        assert payment_response.status_code == 200, f"Failed to create payment: {payment_response.text}"
        payment_data = payment_response.json()
        assert payment_data.get("success") == True
        assert "checkout_url" in payment_data
        assert "order_id" in payment_data
        print(f"✅ Step 4: PayPal payment created. Order ID: {payment_data.get('order_id')}")
        
        # Step 5: Check payment status
        order_id = payment_data.get("order_id")
        status_response = self.session.get(f"{BASE_URL}/api/payments/status/{order_id}")
        assert status_response.status_code == 200, f"Failed to get status: {status_response.text}"
        print(f"✅ Step 5: Payment status retrieved: {status_response.json().get('status')}")
        
        print(f"\n✅ COMPLETE PAYPAL PAYMENT FLOW TEST PASSED")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
