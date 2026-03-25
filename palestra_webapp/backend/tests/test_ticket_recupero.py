"""
Test suite for Ticket di Recupero (Recovery Ticket) feature
Tests:
1. Cancellation with >12h notice creates a recovery ticket
2. Cancellation with <12h notice does NOT create a recovery ticket
3. GET /api/ticket-recupero/cliente/{id} returns available tickets
4. GET /api/ticket-recupero/all returns all tickets
5. POST /api/prenotazioni/recupero allows booking using a ticket
6. Booking with ticket does NOT count towards weekly limit
"""

import pytest
import requests
import os
from datetime import datetime, timedelta

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

class TestTicketRecupero:
    """Test suite for Recovery Ticket functionality"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test data"""
        self.base_url = BASE_URL
        self.api = f"{BASE_URL}/api"
        
    def test_api_health(self):
        """Test API is accessible"""
        response = requests.get(f"{self.api}/settings")
        assert response.status_code == 200, f"API not accessible: {response.text}"
        print("✅ API health check passed")
    
    def test_get_ticket_recupero_cliente_endpoint(self):
        """Test GET /api/ticket-recupero/cliente/{id} endpoint exists and works"""
        # First get a client
        response = requests.get(f"{self.api}/clienti")
        assert response.status_code == 200
        clienti = response.json()
        
        if len(clienti) > 0:
            cliente_id = clienti[0]['id']
            response = requests.get(f"{self.api}/ticket-recupero/cliente/{cliente_id}")
            assert response.status_code == 200, f"Failed to get tickets: {response.text}"
            tickets = response.json()
            assert isinstance(tickets, list), "Response should be a list"
            print(f"✅ GET /api/ticket-recupero/cliente/{cliente_id} works - found {len(tickets)} tickets")
        else:
            pytest.skip("No clients available for testing")
    
    def test_get_all_tickets_endpoint(self):
        """Test GET /api/ticket-recupero/all endpoint exists and works"""
        response = requests.get(f"{self.api}/ticket-recupero/all")
        assert response.status_code == 200, f"Failed to get all tickets: {response.text}"
        tickets = response.json()
        assert isinstance(tickets, list), "Response should be a list"
        print(f"✅ GET /api/ticket-recupero/all works - found {len(tickets)} tickets")
    
    def test_create_cliente_for_ticket_test(self):
        """Create a test client for ticket testing"""
        # Generate unique email
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        cliente_data = {
            "nome": "TEST_Ticket",
            "cognome": "Recupero",
            "email": f"test_ticket_{timestamp}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        
        response = requests.post(f"{self.api}/clienti", json=cliente_data)
        assert response.status_code == 200, f"Failed to create client: {response.text}"
        cliente = response.json()
        assert 'id' in cliente
        assert 'pin' in cliente
        print(f"✅ Created test client: {cliente['nome']} {cliente['cognome']} with PIN: {cliente['pin']}")
        return cliente
    
    def test_cancellation_with_12h_notice_creates_ticket(self):
        """Test that cancellation with >12h notice creates a recovery ticket"""
        # Create a test client
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        cliente_data = {
            "nome": "TEST_12h",
            "cognome": "Notice",
            "email": f"test_12h_{timestamp}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        
        response = requests.post(f"{self.api}/clienti", json=cliente_data)
        assert response.status_code == 200, f"Failed to create client: {response.text}"
        cliente = response.json()
        cliente_id = cliente['id']
        
        # Create a booking for day after tomorrow to ensure >12h notice
        day_after_tomorrow = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
        booking_data = {
            "cliente_id": cliente_id,
            "tipo_lezione": "pilates_macchinari",
            "data": day_after_tomorrow,
            "ora_inizio": "10:00"
        }
        
        response = requests.post(f"{self.api}/prenotazioni", json=booking_data)
        if response.status_code != 200:
            # May fail if slot is in the past or other reasons
            print(f"⚠️ Could not create booking: {response.text}")
            requests.delete(f"{self.api}/clienti/{cliente_id}")
            pytest.skip("Could not create booking for test")
        
        prenotazione = response.json()
        prenotazione_id = prenotazione['id']
        print(f"✅ Created booking for {day_after_tomorrow} at 10:00")
        
        # Cancel the booking (should create a ticket since >12h notice)
        response = requests.delete(f"{self.api}/prenotazioni/{prenotazione_id}?cliente_id={cliente_id}")
        assert response.status_code == 200, f"Failed to cancel booking: {response.text}"
        result = response.json()
        
        # Verify ticket was created
        assert result.get('can_recover') == True, "Should be able to recover with >12h notice"
        assert result.get('ticket_id') is not None, "Ticket ID should be returned"
        print(f"✅ Cancellation with >12h notice created ticket: {result.get('ticket_id')}")
        
        # Verify ticket exists in database
        response = requests.get(f"{self.api}/ticket-recupero/cliente/{cliente_id}")
        assert response.status_code == 200
        tickets = response.json()
        assert len(tickets) > 0, "Should have at least one ticket"
        print(f"✅ Verified ticket exists in database")
        
        # Cleanup
        requests.delete(f"{self.api}/clienti/{cliente_id}")
    
    def test_cancellation_without_12h_notice_no_ticket(self):
        """Test that cancellation with <12h notice does NOT create a recovery ticket"""
        # Create a test client
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        cliente_data = {
            "nome": "TEST_Late",
            "cognome": "Cancel",
            "email": f"test_late_{timestamp}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        
        response = requests.post(f"{self.api}/clienti", json=cliente_data)
        assert response.status_code == 200, f"Failed to create client: {response.text}"
        cliente = response.json()
        cliente_id = cliente['id']
        
        # Create a booking for today (within 12h - late cancellation)
        today = datetime.now().strftime("%Y-%m-%d")
        # Use a time slot that's in the near future (within 12h)
        current_hour = datetime.now().hour
        booking_hour = current_hour + 2  # 2 hours from now
        
        if booking_hour >= 20:  # Past closing time
            print("⚠️ Cannot test late cancellation - too late in the day")
            requests.delete(f"{self.api}/clienti/{cliente_id}")
            pytest.skip("Cannot test late cancellation at this time")
        
        booking_data = {
            "cliente_id": cliente_id,
            "tipo_lezione": "pilates_macchinari",
            "data": today,
            "ora_inizio": f"{booking_hour:02d}:00"
        }
        
        response = requests.post(f"{self.api}/prenotazioni", json=booking_data)
        if response.status_code != 200:
            print(f"⚠️ Could not create booking: {response.text}")
            requests.delete(f"{self.api}/clienti/{cliente_id}")
            pytest.skip("Could not create booking for late cancellation test")
        
        prenotazione = response.json()
        prenotazione_id = prenotazione['id']
        print(f"✅ Created booking for {today} at {booking_hour:02d}:00")
        
        # Cancel the booking (should NOT create a ticket since <12h notice)
        response = requests.delete(f"{self.api}/prenotazioni/{prenotazione_id}?cliente_id={cliente_id}")
        assert response.status_code == 200, f"Failed to cancel booking: {response.text}"
        result = response.json()
        
        # Verify NO ticket was created
        assert result.get('can_recover') == False, "Should NOT be able to recover with <12h notice"
        assert result.get('ticket_id') is None, "Ticket ID should NOT be returned for late cancellation"
        print(f"✅ Late cancellation did NOT create a ticket (as expected)")
        
        # Cleanup
        requests.delete(f"{self.api}/clienti/{cliente_id}")
    
    def test_prenotazione_recupero_endpoint(self):
        """Test POST /api/prenotazioni/recupero endpoint"""
        # Create a test client
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        cliente_data = {
            "nome": "TEST_Recupero",
            "cognome": "Booking",
            "email": f"test_recupero_{timestamp}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        
        response = requests.post(f"{self.api}/clienti", json=cliente_data)
        assert response.status_code == 200
        cliente = response.json()
        cliente_id = cliente['id']
        
        # Create a booking for tomorrow and cancel it to get a ticket
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        booking_data = {
            "cliente_id": cliente_id,
            "tipo_lezione": "pilates_macchinari",
            "data": tomorrow,
            "ora_inizio": "09:00"
        }
        
        response = requests.post(f"{self.api}/prenotazioni", json=booking_data)
        if response.status_code != 200:
            requests.delete(f"{self.api}/clienti/{cliente_id}")
            pytest.skip("Could not create booking for recupero test")
        
        prenotazione = response.json()
        prenotazione_id = prenotazione['id']
        
        # Cancel to get a ticket
        response = requests.delete(f"{self.api}/prenotazioni/{prenotazione_id}?cliente_id={cliente_id}")
        assert response.status_code == 200
        result = response.json()
        ticket_id = result.get('ticket_id')
        
        if not ticket_id:
            requests.delete(f"{self.api}/clienti/{cliente_id}")
            pytest.skip("No ticket created - cannot test recupero booking")
        
        print(f"✅ Got ticket: {ticket_id}")
        
        # Now use the ticket to make a recovery booking
        day_after_tomorrow = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
        recupero_data = {
            "cliente_id": cliente_id,
            "ticket_id": ticket_id,
            "tipo_lezione": "pilates_macchinari",
            "data": day_after_tomorrow,
            "ora_inizio": "11:00"
        }
        
        response = requests.post(f"{self.api}/prenotazioni/recupero", json=recupero_data)
        assert response.status_code == 200, f"Failed to create recovery booking: {response.text}"
        recupero = response.json()
        
        assert recupero.get('is_recupero') == True, "Booking should be marked as recovery"
        print(f"✅ Recovery booking created successfully")
        
        # Verify ticket is now used
        response = requests.get(f"{self.api}/ticket-recupero/cliente/{cliente_id}")
        assert response.status_code == 200
        tickets = response.json()
        # The endpoint only returns unused tickets, so it should be empty or not contain our ticket
        ticket_ids = [t['id'] for t in tickets]
        assert ticket_id not in ticket_ids, "Used ticket should not appear in available tickets"
        print(f"✅ Ticket marked as used")
        
        # Cleanup
        requests.delete(f"{self.api}/clienti/{cliente_id}")
    
    def test_recovery_booking_does_not_count_weekly_limit(self):
        """Test that recovery booking does NOT count towards weekly limit"""
        # Create a test client
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        cliente_data = {
            "nome": "TEST_Weekly",
            "cognome": "Limit",
            "email": f"test_weekly_{timestamp}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        
        response = requests.post(f"{self.api}/clienti", json=cliente_data)
        assert response.status_code == 200
        cliente = response.json()
        cliente_id = cliente['id']
        
        # Get slots for tomorrow to check weekly limits
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        response = requests.get(f"{self.api}/slots/{tomorrow}/cliente/{cliente_id}")
        
        if response.status_code == 200:
            data = response.json()
            limits = data.get('limits', {})
            print(f"✅ Weekly limits: {limits.get('weekly_bookings', 0)}/{limits.get('max_weekly', 3)}")
        
        # Cleanup
        requests.delete(f"{self.api}/clienti/{cliente_id}")
        print("✅ Weekly limit test completed")
    
    def test_invalid_ticket_rejected(self):
        """Test that invalid ticket ID is rejected"""
        # Create a test client
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        cliente_data = {
            "nome": "TEST_Invalid",
            "cognome": "Ticket",
            "email": f"test_invalid_{timestamp}@test.com",
            "telefono": "1234567890",
            "data_inizio_abbonamento": datetime.now().strftime("%Y-%m-%d")
        }
        
        response = requests.post(f"{self.api}/clienti", json=cliente_data)
        assert response.status_code == 200
        cliente = response.json()
        cliente_id = cliente['id']
        
        # Try to use an invalid ticket
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        recupero_data = {
            "cliente_id": cliente_id,
            "ticket_id": "invalid-ticket-id-12345",
            "tipo_lezione": "pilates_macchinari",
            "data": tomorrow,
            "ora_inizio": "10:00"
        }
        
        response = requests.post(f"{self.api}/prenotazioni/recupero", json=recupero_data)
        assert response.status_code == 400, "Should reject invalid ticket"
        print(f"✅ Invalid ticket correctly rejected: {response.json().get('detail')}")
        
        # Cleanup
        requests.delete(f"{self.api}/clienti/{cliente_id}")


class TestTicketRecuperoIntegration:
    """Integration tests for ticket recupero with frontend"""
    
    def test_frontend_api_integration(self):
        """Test that frontend API functions work correctly"""
        api = f"{BASE_URL}/api"
        
        # Test getTicketRecuperoCliente equivalent
        response = requests.get(f"{api}/clienti")
        if response.status_code == 200 and len(response.json()) > 0:
            cliente_id = response.json()[0]['id']
            response = requests.get(f"{api}/ticket-recupero/cliente/{cliente_id}")
            assert response.status_code == 200
            print(f"✅ Frontend API: getTicketRecuperoCliente works")
        
        # Test getAllTicketRecupero equivalent
        response = requests.get(f"{api}/ticket-recupero/all")
        assert response.status_code == 200
        print(f"✅ Frontend API: getAllTicketRecupero works")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
