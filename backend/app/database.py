import logging
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, MongoClient
from pymongo.database import Database
from .config import get_settings

logger = logging.getLogger("timetable.db")

_async_client: Optional[AsyncIOMotorClient] = None
_sync_client: Optional[MongoClient] = None
_db_name_override: Optional[str] = None


def set_db_name_override(db_name: Optional[str]) -> None:
    global _db_name_override
    _db_name_override = db_name


def get_db_name() -> str:
    return _db_name_override or get_settings().MONGODB_DB_NAME


def get_async_client() -> AsyncIOMotorClient:
    global _async_client
    if _async_client is None:
        settings = get_settings()
        _async_client = AsyncIOMotorClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)
    return _async_client


def get_sync_client() -> MongoClient:
    global _sync_client
    if _sync_client is None:
        settings = get_settings()
        _sync_client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)
    return _sync_client


def get_async_db() -> AsyncIOMotorDatabase:
    return get_async_client()[get_db_name()]


def get_sync_db() -> Database:
    return get_sync_client()[get_db_name()]


def ensure_indexes(db: Optional[Database] = None) -> None:
    """Create unique and query indexes across all MongoDB collections."""
    database = db if db is not None else get_sync_db()

    database.users.create_index([("email", ASCENDING)], unique=True)
    database.departments.create_index([("code", ASCENDING)], unique=True)
    database.academic_years.create_index([("department_id", ASCENDING), ("code", ASCENDING)], unique=True)
    database.divisions.create_index([("department_id", ASCENDING), ("code", ASCENDING)], unique=True)
    database.batches.create_index([("division_id", ASCENDING), ("code", ASCENDING)], unique=True)
    database.subjects.create_index([("code", ASCENDING)], unique=True)
    database.teachers.create_index([("teacher_id", ASCENDING)], unique=True)
    database.teachers.create_index([("email", ASCENDING)], unique=True)
    database.subject_allocations.create_index(
        [
            ("subject_id", ASCENDING),
            ("division_id", ASCENDING),
            ("batch_id", ASCENDING),
            ("session_category", ASCENDING),
        ],
        unique=True,
    )
    database.classrooms.create_index([("room_code", ASCENDING)], unique=True)
    database.laboratories.create_index([("lab_code", ASCENDING)], unique=True)
    database.shifts.create_index([("code", ASCENDING)], unique=True)
    database.time_slots.create_index(
        [("shift_id", ASCENDING), ("day", ASCENDING), ("period_number", ASCENDING)],
        unique=True,
    )
    database.electives.create_index([("code", ASCENDING)], unique=True)
    database.timetable_versions.create_index([("created_at", ASCENDING)])
    database.timetable_sessions.create_index([("version_id", ASCENDING), ("day", ASCENDING), ("period_number", ASCENDING)])
    database.timetable_sessions.create_index([("version_id", ASCENDING), ("division_id", ASCENDING)])
    database.timetable_sessions.create_index([("version_id", ASCENDING), ("room_id", ASCENDING)])
    logger.info("MongoDB indexes ensured on database '%s'", database.name)


async def ensure_indexes_async() -> None:
    ensure_indexes(get_sync_db())


def close_db_clients() -> None:
    global _async_client, _sync_client
    if _async_client is not None:
        _async_client.close()
        _async_client = None
    if _sync_client is not None:
        _sync_client.close()
        _sync_client = None
