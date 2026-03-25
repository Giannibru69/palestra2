"""
PilatesFlow Backend Tests - Iteration 4
Testing new features:
- 60-minute slot duration
- Google Calendar integration (calendar-blocks endpoint)
- Blocked slots visualization (bloccato, motivo_blocco fields)
- Recovery ticket email functionality
"""
import pytest
import requests
import os
from datetime import datetime, timedelta

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

def get_next_weekday():
    """Get next Monday date string"""
    today = datetime.now()
    days_until_monday = (7 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    next_monday = today + timedelta(days=days_until_monday)
    return next_monday.strftime('%Y-%m-%d')

class TestHealthAndSettings:
    """Basic health and settings tests"""
    
    def test_api_root(self):
        """Test API root endpoint"""
        response = requests.get(f"{BASE_URL}/api/")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "PilatesFlow API"
        print("✅ API root endpoint working")
    
    def test_settings_slot_duration(self):
        """Test that slot duration is 60 minutes"""
        response = requests.get(f"{BASE_URL}/api/settings")
        assert response.status_code == 200
        data = response.json()
        assert data.get("slot_duration") == 60, f"Expected 60 minutes, got {data.get('slot_duration')}"
        print(f"✅ Slot duration is {data.get('slot_duration')} minutes")


class TestCalendarBlocks:
    """Test Google Calendar integration endpoints"""
    
    def test_calendar_blocks_endpoint(self):
        """Test /api/calendar-blocks/{data} endpoint"""
        test_date = get_next_weekday()
        response = requests.get(f"{BASE_URL}/api/calendar-blocks/{test_date}")
        assert response.status_code == 200
        data = response.json()
        assert "data" in data
        assert "blocked_events" in data
        assert "count" in data
        assert data["data"] == test_date
        print(f"✅ Calendar blocks endpoint working for {test_date}")
        print(f"   Blocked events count: {data['count']}")
    
    def test_calendar_blocks_week_endpoint(self):
        """Test /api/calendar-blocks-week endpoint"""
        test_date = get_next_weekday()
        response = requests.get(f"{BASE_URL}/api/calendar-blocks-week?start_date={test_date}")
        assert response.status_code == 200
        data = response.json()
        assert "start_date" in data
        assert "blocks_by_date" in data
        assert "total_blocked_days" in data
        print(f"✅ Calendar blocks week endpoint working")
        print(f"   Total blocked days: {data['total_blocked_days']}")


class TestSlotsWithBlockedFields:
    """Test slots endpoints include blocked fields"""
    
    def test_slots_have_bloccato_field(self):
        """Test /api/slots/{data} includes bloccato and motivo_blocco fields"""
        test_date = get_next_weekday()
        response = requests.get(f"{BASE_URL}/api/slots/{test_date}")
        assert response.status_code == 200
        data = response.json()
        
        # Check response structure
        assert "slots" in data or "blocked_day" in data
        
        if data.get("blocked_day"):
            print(f"✅ Day {test_date} is blocked: {data.get('block_reason')}")
            return
        
        slots = data.get("slots", [])
        assert len(slots) > 0, "Expected at least one slot"
        
        first_slot = slots[0]
        assert "bloccato" in first_slot, "Missing 'bloccato' field in slot"
        assert "motivo_blocco" in first_slot, "Missing 'motivo_blocco' field in slot"
        print(f"✅ Slots include 'bloccato' and 'motivo_blocco' fields")
        print(f"   First slot bloccato: {first_slot.get('bloccato')}")
    
    def test_slots_60_minute_duration(self):
        """Test that slots are 60 minutes apart"""
        test_date = get_next_weekday()
        response = requests.get(f"{BASE_URL}/api/slots/{test_date}")
        assert response.status_code == 200
        data = response.json()
        
        if data.get("blocked_day"):
            pytest.skip("Day is blocked")
        
        slots = data.get("slots", [])
        assert len(slots) > 0, "Expected at least one slot"
        
        first_slot = slots[0]
        start = datetime.strptime(first_slot["ora_inizio"], "%H:%M")
        end = datetime.strptime(first_slot["ora_fine"], "%H:%M")
        duration = (end - start).seconds // 60
        
        assert duration == 60, f"Expected 60 minutes, got {duration}"
        print(f"✅ Slot duration is 60 minutes ({first_slot['ora_inizio']} - {first_slot['ora_fine']})")
    
    def test_slots_for_cliente_have_blocked_fields(self):
        """Test /api/slots/{data}/cliente/{cliente_id} includes blocked fields"""
        test_date = get_next_weekday()
        
        # Get a cliente ID first
        clienti_response = requests.get(f"{BASE_URL}/api/clienti")
        assert clienti_response.status_code == 200
        clienti = clienti_response.json()
        
        if not clienti:
            pytest.skip("No clients available for testing")
        
        cliente_id = clienti[0]["id"]
        
        response = requests.get(f"{BASE_URL}/api/slots/{test_date}/cliente/{cliente_id}")
        assert response.status_code == 200
        data = response.json()
        
        # Check for blocked_day field at response level
        assert "blocked_day" in data or "slots" in data
        
        if data.get("blocked_day"):
            assert "block_reason" in data or data.get("block_reason") is None
            print(f"✅ Day is blocked with reason: {data.get('block_reason')}")
            return
        
        slots = data.get("slots", [])
        if slots:
            first_slot = slots[0]
            assert "bloccato" in first_slot, "Missing 'bloccato' field"
            assert "motivo_blocco" in first_slot, "Missing 'motivo_blocco' field"
            assert "can_book" in first_slot, "Missing 'can_book' field"
            print(f"✅ Cliente slots include blocked fields and can_book")


class TestAdminAuth:
    """Test admin authentication"""
    
    def test_admin_login_success(self):
        """Test admin login with correct credentials"""
        response = requests.post(f"{BASE_URL}/api/admin/login", json={
            "username": "admin",
            "password": "admin123"
        })
        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert "admin_id" in data
        assert data["username"] == "admin"
        print(f"✅ Admin login successful, token received")
    
    def test_admin_login_invalid(self):
        """Test admin login with wrong credentials"""
        response = requests.post(f"{BASE_URL}/api/admin/login", json={
            "username": "admin",
            "password": "wrongpassword"
        })
        assert response.status_code == 401
        print(f"✅ Admin login correctly rejects invalid credentials")


class TestClienteAuth:
    """Test cliente authentication"""
    
    def test_cliente_login_with_pin(self):
        """Test cliente login with PIN"""
        # First get a cliente with their PIN
        clienti_response = requests.get(f"{BASE_URL}/api/clienti")
        assert clienti_response.status_code == 200
        clienti = clienti_response.json()
        
        if not clienti:
            pytest.skip("No clients available for testing")
        
        cliente = clienti[0]
        pin = cliente.get("pin")
        
        if not pin:
            pytest.skip("Cliente has no PIN")
        
        # Login with PIN
        response = requests.post(f"{BASE_URL}/api/cliente/login?pin={pin}")
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "nome" in data
        assert "cognome" in data
        print(f"✅ Cliente login successful with PIN: {data['nome']} {data['cognome']}")
    
    def test_cliente_login_invalid_pin(self):
        """Test cliente login with invalid PIN"""
        response = requests.post(f"{BASE_URL}/api/cliente/login?pin=000000")
        assert response.status_code == 401
        print(f"✅ Cliente login correctly rejects invalid PIN")


class TestSyncCalendarBlocks:
    """Test calendar sync endpoint"""
    
    def test_sync_calendar_blocks_endpoint(self):
        """Test /api/sync-calendar-blocks/{data} endpoint exists and works"""
        test_date = get_next_weekday()
        response = requests.post(f"{BASE_URL}/api/sync-calendar-blocks/{test_date}")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "cancelled" in data
        assert "tickets_sent" in data
        print(f"✅ Sync calendar blocks endpoint working")
        print(f"   Cancelled: {data['cancelled']}, Tickets sent: {data['tickets_sent']}")


class TestRecoveryTickets:
    """Test recovery ticket endpoints"""
    
    def test_ticket_recupero_cliente_endpoint(self):
        """Test /api/ticket-recupero/cliente/{cliente_id} endpoint"""
        # Get a cliente ID
        clienti_response = requests.get(f"{BASE_URL}/api/clienti")
        assert clienti_response.status_code == 200
        clienti = clienti_response.json()
        
        if not clienti:
            pytest.skip("No clients available for testing")
        
        cliente_id = clienti[0]["id"]
        
        response = requests.get(f"{BASE_URL}/api/ticket-recupero/cliente/{cliente_id}")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        print(f"✅ Recovery tickets endpoint working, found {len(data)} tickets")


class TestWeekendBlocking:
    """Test that weekends are properly blocked"""
    
    def test_saturday_blocked(self):
        """Test that Saturday returns no slots"""
        # Find next Saturday
        today = datetime.now()
        days_until_saturday = (5 - today.weekday()) % 7
        if days_until_saturday == 0:
            days_until_saturday = 7
        saturday = today + timedelta(days=days_until_saturday)
        saturday_str = saturday.strftime('%Y-%m-%d')
        
        response = requests.get(f"{BASE_URL}/api/slots/{saturday_str}")
        assert response.status_code == 200
        data = response.json()
        
        slots = data.get("slots", [])
        assert len(slots) == 0, "Saturday should have no slots"
        assert "chiusa nel weekend" in data.get("message", "").lower() or len(slots) == 0
        print(f"✅ Saturday {saturday_str} correctly has no slots")
    
    def test_sunday_blocked(self):
        """Test that Sunday returns no slots"""
        # Find next Sunday
        today = datetime.now()
        days_until_sunday = (6 - today.weekday()) % 7
        if days_until_sunday == 0:
            days_until_sunday = 7
        sunday = today + timedelta(days=days_until_sunday)
        sunday_str = sunday.strftime('%Y-%m-%d')
        
        response = requests.get(f"{BASE_URL}/api/slots/{sunday_str}")
        assert response.status_code == 200
        data = response.json()
        
        slots = data.get("slots", [])
        assert len(slots) == 0, "Sunday should have no slots"
        print(f"✅ Sunday {sunday_str} correctly has no slots")


class TestLessonTypes:
    """Test lesson types endpoint"""
    
    def test_tipi_lezione(self):
        """Test /api/tipi-lezione endpoint"""
        response = requests.get(f"{BASE_URL}/api/tipi-lezione")
        assert response.status_code == 200
        data = response.json()
        
        expected_types = ["pilates_macchinari", "pilates_tappetino", "fitness", "yoga"]
        for lesson_type in expected_types:
            assert lesson_type in data, f"Missing lesson type: {lesson_type}"
        
        print(f"✅ All lesson types present: {list(data.keys())}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
