"""
Internal Block Service for PilatesFlow
Replaces Google Calendar integration with internal database-based blocking system
"""
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

# Service name mappings
SERVICE_MAPPINGS = {
    'pilates_macchinari': 'Pilates Macchinari',
    'pilates_tappetino': 'Pilates Tappetino',
    'fitness': 'Fitness',
    'yoga': 'Yoga',
}

async def get_blocked_events(db: AsyncIOMotorDatabase, date_str: str) -> List[Dict]:
    """
    Get all blocking events for a specific date from the internal database.
    Returns list of blocked periods with start/end times and affected services.
    """
    try:
        blocchi = await db.blocchi.find({
            "data": date_str,
            "attivo": True
        }, {"_id": 0}).to_list(100)
        
        result = []
        for blocco in blocchi:
            if blocco.get("tutto_il_giorno"):
                result.append({
                    'type': 'full_day',
                    'date': date_str,
                    'reason': blocco.get('motivo', 'Giorno bloccato'),
                    'services': blocco.get('servizi', ['all'])
                })
            else:
                result.append({
                    'type': 'time_slot',
                    'date': date_str,
                    'start_time': blocco.get('ora_inizio'),
                    'end_time': blocco.get('ora_fine'),
                    'reason': blocco.get('motivo', 'Fascia oraria bloccata'),
                    'services': blocco.get('servizi', ['all'])
                })
        
        return result
        
    except Exception as e:
        logger.error(f"Error fetching blocked events: {e}")
        return []


async def is_day_blocked(db: AsyncIOMotorDatabase, date_str: str, service_type: str = None) -> Tuple[bool, Optional[str]]:
    """
    Check if entire day is blocked for a specific service or all services.
    Returns (is_blocked: bool, reason: str or None)
    """
    blocked_events = await get_blocked_events(db, date_str)
    
    for event in blocked_events:
        if event['type'] == 'full_day':
            affected = event.get('services', ['all'])
            if 'all' in affected or service_type is None or service_type in affected:
                return True, event.get('reason', 'Giorno chiuso')
    
    return False, None


async def is_slot_blocked(db: AsyncIOMotorDatabase, date_str: str, ora_inizio: str, ora_fine: str, service_type: str = None) -> Tuple[bool, Optional[str]]:
    """
    Check if a specific time slot is blocked for a specific service.
    Returns (is_blocked: bool, reason: str or None)
    """
    blocked_events = await get_blocked_events(db, date_str)
    
    # First check if entire day is blocked for this service
    for event in blocked_events:
        if event['type'] == 'full_day':
            affected = event.get('services', ['all'])
            if 'all' in affected or service_type is None or service_type in affected:
                return True, event.get('reason', 'Giorno chiuso')
    
    # Then check time-specific blocks
    slot_start = datetime.strptime(ora_inizio, "%H:%M")
    slot_end = datetime.strptime(ora_fine, "%H:%M")
    
    for event in blocked_events:
        if event['type'] == 'time_slot':
            affected = event.get('services', ['all'])
            
            if 'all' not in affected and service_type is not None and service_type not in affected:
                continue
            
            try:
                block_start = datetime.strptime(event['start_time'], "%H:%M")
                block_end = datetime.strptime(event['end_time'], "%H:%M")
                
                # Check if slot overlaps with blocked period
                if slot_start < block_end and slot_end > block_start:
                    return True, event.get('reason', 'Fascia oraria bloccata')
            except ValueError:
                continue
    
    return False, None


async def create_blocco(db: AsyncIOMotorDatabase, blocco_data: Dict) -> Dict:
    """Create a new block"""
    import uuid
    
    blocco = {
        "id": str(uuid.uuid4()),
        "data": blocco_data["data"],
        "tutto_il_giorno": blocco_data.get("tutto_il_giorno", False),
        "ora_inizio": blocco_data.get("ora_inizio"),
        "ora_fine": blocco_data.get("ora_fine"),
        "servizi": blocco_data.get("servizi", ["all"]),
        "motivo": blocco_data.get("motivo", "Bloccato"),
        "attivo": True,
        "created_at": datetime.utcnow().isoformat()
    }
    
    await db.blocchi.insert_one(blocco)
    if "_id" in blocco:
        del blocco["_id"]
    return blocco


async def delete_blocco(db: AsyncIOMotorDatabase, blocco_id: str) -> bool:
    """Delete a block"""
    result = await db.blocchi.delete_one({"id": blocco_id})
    return result.deleted_count > 0


async def get_blocchi_range(db: AsyncIOMotorDatabase, start_date: str, end_date: str) -> List[Dict]:
    """Get all blocks in a date range"""
    blocchi = await db.blocchi.find({
        "data": {"$gte": start_date, "$lte": end_date},
        "attivo": True
    }, {"_id": 0}).to_list(500)
    return blocchi


async def get_all_blocchi(db: AsyncIOMotorDatabase) -> List[Dict]:
    """Get all active blocks"""
    blocchi = await db.blocchi.find({"attivo": True}, {"_id": 0}).to_list(1000)
    return blocchi
