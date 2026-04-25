from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, BackgroundTasks, Depends, Query
from fastapi.responses import RedirectResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import httpx
import sib_api_v3_sdk
from sib_api_v3_sdk.rest import ApiException
import asyncio
import json
import re

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI(title="BizCRM Hub API")

# Create routers
api_router = APIRouter(prefix="/api")
auth_router = APIRouter(prefix="/api/auth")

# ============== CONSTANTS ==============

class UserRole:
    ADMIN = "admin"
    MANAGER = "manager"
    REP = "rep"
    TRAINEE = "trainee"
    CLIENT = "client"

ALL_ROLES = [UserRole.ADMIN, UserRole.MANAGER, UserRole.REP, UserRole.TRAINEE, UserRole.CLIENT]
CAN_EXPORT = [UserRole.ADMIN, UserRole.MANAGER, UserRole.REP]
CAN_DELETE = [UserRole.ADMIN, UserRole.MANAGER]
CAN_EDIT_ALL = [UserRole.ADMIN, UserRole.MANAGER]

class UserStatus:
    ACTIVE = "active"
    PENDING_APPROVAL = "pending_approval"
    SUSPENDED = "suspended"

class LeadStage:
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    WON = "won"
    LOST = "lost"

class DealStage:
    DISCOVERY = "discovery"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    CLOSED_WON = "closed_won"
    CLOSED_LOST = "closed_lost"

class TaskPriority:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"

class TaskStatus:
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class ActivityType:
    EMAIL = "email"
    CALL = "call"
    MEETING = "meeting"
    NOTE = "note"
    TASK = "task"
    STAGE_CHANGE = "stage_change"
    SMS = "sms"
    WHATSAPP = "whatsapp"

class LoyaltyTier:
    BRONZE = "bronze"
    SILVER = "silver"
    GOLD = "gold"
    PLATINUM = "platinum"

# ============== MODELS ==============

class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    role: str = UserRole.TRAINEE
    status: str = UserStatus.ACTIVE
    team_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class LeadCreate(BaseModel):
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    source: Optional[str] = None
    notes: Optional[str] = None
    estimated_value: float = 0
    gender: Optional[str] = None
    social_links: Optional[List[Dict[str, str]]] = None
    social_handles: Optional[Dict[str, str]] = None
    preferences: Optional[Dict[str, Any]] = None

class Lead(BaseModel):
    lead_id: str
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    source: Optional[str] = None
    notes: Optional[str] = None
    stage: str = LeadStage.NEW
    estimated_value: float = 0
    gender: Optional[str] = None
    social_links: Optional[List[Dict[str, str]]] = None
    ai_score: Optional[float] = None
    ai_summary: Optional[str] = None
    churn_risk: Optional[float] = None
    social_handles: Optional[Dict[str, str]] = None
    preferences: Optional[Dict[str, Any]] = None
    last_contact_date: Optional[datetime] = None
    owner_id: str
    assigned_to: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class LeadUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    source: Optional[str] = None
    notes: Optional[str] = None
    stage: Optional[str] = None
    estimated_value: Optional[float] = None
    gender: Optional[str] = None
    social_links: Optional[List[Dict[str, str]]] = None
    social_handles: Optional[Dict[str, str]] = None
    preferences: Optional[Dict[str, Any]] = None
    assigned_to: Optional[str] = None

class ContactCreate(BaseModel):
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    position: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    tags: List[str] = []
    social_links: Optional[List[Dict[str, str]]] = None
    social_handles: Optional[Dict[str, str]] = None
    preferences: Optional[Dict[str, Any]] = None

class Contact(BaseModel):
    contact_id: str
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    position: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    tags: List[str] = []
    social_links: Optional[List[Dict[str, str]]] = None
    social_handles: Optional[Dict[str, str]] = None
    preferences: Optional[Dict[str, Any]] = None
    loyalty_points: int = 0
    loyalty_tier: str = LoyaltyTier.BRONZE
    last_interaction: Optional[datetime] = None
    owner_id: str
    created_at: datetime
    updated_at: datetime

class ContactUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    position: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    social_links: Optional[List[Dict[str, str]]] = None
    social_handles: Optional[Dict[str, str]] = None
    preferences: Optional[Dict[str, Any]] = None

class DealCreate(BaseModel):
    name: str
    contact_id: Optional[str] = None
    lead_id: Optional[str] = None
    value: float = 0
    expected_close_date: Optional[datetime] = None
    notes: Optional[str] = None

class Deal(BaseModel):
    deal_id: str
    name: str
    contact_id: Optional[str] = None
    lead_id: Optional[str] = None
    value: float = 0
    stage: str = DealStage.DISCOVERY
    probability: float = 20
    expected_close_date: Optional[datetime] = None
    actual_close_date: Optional[datetime] = None
    notes: Optional[str] = None
    owner_id: str
    created_at: datetime
    updated_at: datetime

class DealUpdate(BaseModel):
    name: Optional[str] = None
    contact_id: Optional[str] = None
    lead_id: Optional[str] = None
    value: Optional[float] = None
    stage: Optional[str] = None
    probability: Optional[float] = None
    expected_close_date: Optional[datetime] = None
    notes: Optional[str] = None

class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: str = TaskPriority.MEDIUM
    related_lead_id: Optional[str] = None
    related_contact_id: Optional[str] = None
    related_deal_id: Optional[str] = None
    assigned_to: Optional[str] = None
    reminder_at: Optional[datetime] = None
    is_automated: bool = False

class Task(BaseModel):
    task_id: str
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: str = TaskPriority.MEDIUM
    status: str = TaskStatus.TODO
    related_lead_id: Optional[str] = None
    related_contact_id: Optional[str] = None
    related_deal_id: Optional[str] = None
    owner_id: str
    assigned_to: Optional[str] = None
    reminder_at: Optional[datetime] = None
    reminder_sent: bool = False
    is_automated: bool = False
    created_at: datetime
    updated_at: datetime

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    reminder_at: Optional[datetime] = None

class ActivityCreate(BaseModel):
    type: str
    title: str
    description: Optional[str] = None
    related_lead_id: Optional[str] = None
    related_contact_id: Optional[str] = None
    related_deal_id: Optional[str] = None

class Activity(BaseModel):
    activity_id: str
    type: str
    title: str
    description: Optional[str] = None
    related_lead_id: Optional[str] = None
    related_contact_id: Optional[str] = None
    related_deal_id: Optional[str] = None
    user_id: str
    created_at: datetime

class EmailSendRequest(BaseModel):
    to_email: str
    subject: str
    content: str
    contact_id: Optional[str] = None
    lead_id: Optional[str] = None

class SMSRequest(BaseModel):
    to_phone: str
    message: str
    contact_id: Optional[str] = None
    lead_id: Optional[str] = None

class WhatsAppRequest(BaseModel):
    to_phone: str
    message: str
    contact_id: Optional[str] = None
    lead_id: Optional[str] = None

class VoiceQueryRequest(BaseModel):
    query: str

class EmailSequence(BaseModel):
    sequence_id: str
    name: str
    steps: List[Dict[str, Any]]
    trigger_type: str
    is_active: bool = True
    created_at: datetime

class LoyaltyTransaction(BaseModel):
    transaction_id: str
    contact_id: str
    points: int
    type: str
    description: str
    created_at: datetime

class PaymentCreate(BaseModel):
    contact_id: str
    amount: float
    currency: str = "usd"
    description: Optional[str] = None

class AppointmentCreate(BaseModel):
    title: str
    description: Optional[str] = None
    start_time: str
    end_time: str
    attendees: List[str] = []
    location: Optional[str] = None
    related_lead_id: Optional[str] = None
    related_contact_id: Optional[str] = None
    related_deal_id: Optional[str] = None
    status: str = "scheduled"

class AppointmentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    attendees: Optional[List[str]] = None
    location: Optional[str] = None
    related_lead_id: Optional[str] = None
    related_contact_id: Optional[str] = None
    related_deal_id: Optional[str] = None
    status: Optional[str] = None

class AIChatMessage(BaseModel):
    message: str
    session_id: Optional[str] = None

# ============== AUTH HELPERS ==============

async def get_current_user(request: Request) -> User:
    session_token = request.cookies.get("session_token")
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.split(" ")[1]
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    expires_at = session["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")
    
    user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    return User(**user)

async def get_optional_user(request: Request) -> Optional[User]:
    try:
        return await get_current_user(request)
    except HTTPException:
        return None

# ============== HELPER FUNCTIONS ==============

async def log_activity(user_id: str, activity_type: str, title: str, description: str = None, lead_id: str = None, contact_id: str = None, deal_id: str = None):
    activity_id = f"activity_{uuid.uuid4().hex[:12]}"
    activity = {
        "activity_id": activity_id,
        "type": activity_type,
        "title": title,
        "description": description,
        "related_lead_id": lead_id,
        "related_contact_id": contact_id,
        "related_deal_id": deal_id,
        "user_id": user_id,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.activities.insert_one(activity)
    return activity

async def update_contact_last_interaction(contact_id: str):
    await db.contacts.update_one(
        {"contact_id": contact_id},
        {"$set": {"last_interaction": datetime.now(timezone.utc).isoformat()}}
    )

async def calculate_loyalty_tier(points: int) -> str:
    if points >= 10000:
        return LoyaltyTier.PLATINUM
    elif points >= 5000:
        return LoyaltyTier.GOLD
    elif points >= 1000:
        return LoyaltyTier.SILVER
    return LoyaltyTier.BRONZE

async def add_loyalty_points(contact_id: str, points: int, description: str):
    contact = await db.contacts.find_one({"contact_id": contact_id}, {"_id": 0})
    if not contact:
        return None
    
    new_points = contact.get("loyalty_points", 0) + points
    new_tier = await calculate_loyalty_tier(new_points)
    
    await db.contacts.update_one(
        {"contact_id": contact_id},
        {"$set": {"loyalty_points": new_points, "loyalty_tier": new_tier}}
    )
    
    transaction = {
        "transaction_id": f"ltx_{uuid.uuid4().hex[:12]}",
        "contact_id": contact_id,
        "points": points,
        "type": "earn" if points > 0 else "redeem",
        "description": description,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.loyalty_transactions.insert_one(transaction)

# ============== RBAC HELPERS ==============

def require_role(*allowed_roles):
    async def dependency(user: User = Depends(get_current_user)):
        if user.status != UserStatus.ACTIVE:
            raise HTTPException(status_code=403, detail="Account pending approval")
        if user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return dependency

def require_active(user: User = Depends(get_current_user)):
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(status_code=403, detail="Account pending approval")
    return user

async def log_audit(user_id: str, user_name: str, action: str, entity_type: str, entity_id: str = None, details: str = None):
    audit = {
        "audit_id": f"audit_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "user_name": user_name,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "details": details,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    await db.audit_logs.insert_one(audit)
    
    return {"new_points": new_points, "new_tier": new_tier}

# ============== AUTH ROUTES ==============

@auth_router.post("/session")
async def create_session(request: Request, response: Response):
    data = await request.json()
    session_id = data.get("session_id")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    
    async with httpx.AsyncClient() as client:
        auth_response = await client.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id}
        )
        
        if auth_response.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid session_id")
        
        user_data = auth_response.json()
    
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    super_admin_email = os.environ.get("SUPER_ADMIN_EMAIL", "")
    
    existing_user = await db.users.find_one({"email": user_data["email"]}, {"_id": 0})
    if existing_user:
        user_id = existing_user["user_id"]
        # Auto-promote super admin if not already admin
        if user_data["email"].lower() == super_admin_email.lower() and existing_user.get("role") != UserRole.ADMIN:
            await db.users.update_one({"user_id": user_id}, {"$set": {"role": UserRole.ADMIN, "status": UserStatus.ACTIVE}})
    else:
        # Determine role and status for new user
        is_super_admin = user_data["email"].lower() == super_admin_email.lower()
        new_user = {
            "user_id": user_id,
            "email": user_data["email"],
            "name": user_data["name"],
            "picture": user_data.get("picture"),
            "role": UserRole.ADMIN if is_super_admin else UserRole.TRAINEE,
            "status": UserStatus.ACTIVE if is_super_admin else UserStatus.PENDING_APPROVAL,
            "team_id": None,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.users.insert_one(new_user)
        if not is_super_admin:
            await log_audit(user_id, user_data["name"], "user_registered", "user", user_id, "New user pending approval")
    
    session_token = user_data.get("session_token", f"sess_{uuid.uuid4().hex}")
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    session = {
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": expires_at.isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.user_sessions.insert_one(session)
    
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 60 * 60
    )
    
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    return user

@auth_router.get("/me")
async def get_me(user: User = Depends(get_current_user)):
    return user.model_dump()

@auth_router.post("/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    
    response.delete_cookie(key="session_token", path="/")
    return {"message": "Logged out"}

@auth_router.put("/role/{user_id}")
async def update_user_role(user_id: str, request: Request, current_user: User = Depends(get_current_user)):
    data = await request.json()
    role = data.get("role")
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can update roles")
    
    if role not in ALL_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    
    result = await db.users.update_one({"user_id": user_id}, {"$set": {"role": role}})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    await log_audit(current_user.user_id, current_user.name, "role_changed", "user", user_id, f"Role changed to {role}")
    return {"message": "Role updated"}

@auth_router.put("/approve/{user_id}")
async def approve_user(user_id: str, request: Request, current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can approve users")
    
    data = await request.json()
    role = data.get("role", UserRole.REP)
    if role not in ALL_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    
    result = await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"status": UserStatus.ACTIVE, "role": role}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    await log_audit(current_user.user_id, current_user.name, "user_approved", "user", user_id, f"Approved as {role}")
    return {"message": "User approved"}

@auth_router.put("/suspend/{user_id}")
async def suspend_user(user_id: str, current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can suspend users")
    if user_id == current_user.user_id:
        raise HTTPException(status_code=400, detail="Cannot suspend yourself")
    
    result = await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"status": UserStatus.SUSPENDED}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    await log_audit(current_user.user_id, current_user.name, "user_suspended", "user", user_id)
    return {"message": "User suspended"}

@api_router.get("/admin/users")
async def get_all_users(user: User = Depends(require_role(UserRole.ADMIN))):
    users = await db.users.find({}, {"_id": 0}).to_list(500)
    return users

@api_router.get("/admin/audit-logs")
async def get_audit_logs(
    limit: int = Query(default=100, le=500),
    user: User = Depends(require_role(UserRole.ADMIN))
):
    logs = await db.audit_logs.find({}, {"_id": 0}).sort("timestamp", -1).to_list(limit)
    return logs

@api_router.get("/user/permissions")
async def get_user_permissions(user: User = Depends(get_current_user)):
    return {
        "role": user.role,
        "status": user.status,
        "can_export": user.role in CAN_EXPORT,
        "can_delete": user.role in CAN_DELETE,
        "can_edit_all": user.role in CAN_EDIT_ALL,
        "can_manage_users": user.role == UserRole.ADMIN,
        "can_view_audit": user.role == UserRole.ADMIN,
        "can_create": user.role in [UserRole.ADMIN, UserRole.MANAGER, UserRole.REP],
    }

# ============== LEAD ROUTES ==============

@api_router.get("/leads", response_model=List[Lead])
async def get_leads(user: User = Depends(require_active)):
    query = {}
    if user.role in [UserRole.TRAINEE, UserRole.REP]:
        query["$or"] = [{"owner_id": user.user_id}, {"assigned_to": user.user_id}]
    elif user.role == UserRole.MANAGER and user.team_id:
        team_members = await db.users.find({"team_id": user.team_id}, {"_id": 0, "user_id": 1}).to_list(100)
        member_ids = [m["user_id"] for m in team_members]
        query["owner_id"] = {"$in": member_ids}
    elif user.role == UserRole.CLIENT:
        query["assigned_to"] = user.user_id
    
    leads = await db.leads.find(query, {"_id": 0}).to_list(1000)
    return leads

@api_router.post("/leads/check-duplicate")
async def check_lead_duplicate(lead: LeadCreate, user: User = Depends(require_active)):
    """Fuzzy duplicate detection for leads"""
    duplicates = []
    name_lower = (lead.name or "").lower().strip()
    email_lower = (lead.email or "").lower().strip()
    
    # Exact email match
    if email_lower:
        exact_email = await db.leads.find({"email": {"$regex": f"^{re.escape(email_lower)}$", "$options": "i"}}, {"_id": 0}).to_list(5)
        for e in exact_email:
            duplicates.append({**e, "match_type": "exact_email", "confidence": 100})
    
    # Fuzzy name match (contains or similar)
    if name_lower and len(name_lower) >= 2:
        name_parts = name_lower.split()
        name_query = {"$or": []}
        for part in name_parts:
            if len(part) >= 2:
                name_query["$or"].append({"name": {"$regex": re.escape(part), "$options": "i"}})
        if name_query["$or"]:
            similar_names = await db.leads.find(name_query, {"_id": 0}).to_list(10)
            seen_ids = {d["lead_id"] for d in duplicates}
            for s in similar_names:
                if s["lead_id"] not in seen_ids:
                    # Calculate simple similarity
                    s_name = (s.get("name") or "").lower()
                    if s_name == name_lower:
                        conf = 95
                    elif name_lower in s_name or s_name in name_lower:
                        conf = 75
                    else:
                        conf = 50
                    duplicates.append({**s, "match_type": "fuzzy_name", "confidence": conf})
    
    # Phone match
    if lead.phone:
        phone_clean = re.sub(r'\D', '', lead.phone)
        if len(phone_clean) >= 7:
            phone_matches = await db.leads.find({"phone": {"$regex": phone_clean[-7:]}}, {"_id": 0}).to_list(5)
            seen_ids = {d["lead_id"] for d in duplicates}
            for p in phone_matches:
                if p["lead_id"] not in seen_ids:
                    duplicates.append({**p, "match_type": "phone_match", "confidence": 85})
    
    return {"duplicates": duplicates[:5]}

@api_router.post("/leads/merge")
async def merge_leads(request: Request, user: User = Depends(require_role(UserRole.ADMIN, UserRole.MANAGER))):
    data = await request.json()
    keep_id = data.get("keep_id")
    merge_id = data.get("merge_id")
    if not keep_id or not merge_id:
        raise HTTPException(status_code=400, detail="keep_id and merge_id required")
    
    keep = await db.leads.find_one({"lead_id": keep_id}, {"_id": 0})
    merge = await db.leads.find_one({"lead_id": merge_id}, {"_id": 0})
    if not keep or not merge:
        raise HTTPException(status_code=404, detail="Lead not found")
    
    # Merge: fill empty fields from merge into keep
    update_fields = {}
    for field in ["email", "phone", "company", "source", "notes", "gender"]:
        if not keep.get(field) and merge.get(field):
            update_fields[field] = merge[field]
    if merge.get("estimated_value", 0) > keep.get("estimated_value", 0):
        update_fields["estimated_value"] = merge["estimated_value"]
    if merge.get("social_links"):
        existing = keep.get("social_links") or []
        update_fields["social_links"] = existing + merge["social_links"]
    if merge.get("notes") and keep.get("notes"):
        update_fields["notes"] = f"{keep['notes']}\n---\n{merge['notes']}"
    
    update_fields["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.leads.update_one({"lead_id": keep_id}, {"$set": update_fields})
    
    # Move activities from merge to keep
    await db.activities.update_many({"related_lead_id": merge_id}, {"$set": {"related_lead_id": keep_id}})
    await db.leads.delete_one({"lead_id": merge_id})
    
    await log_audit(user.user_id, user.name, "lead_merged", "lead", keep_id, f"Merged {merge_id} into {keep_id}")
    
    merged = await db.leads.find_one({"lead_id": keep_id}, {"_id": 0})
    return merged

@api_router.post("/leads", response_model=Lead)
async def create_lead(lead: LeadCreate, background_tasks: BackgroundTasks, user: User = Depends(require_active)):
    lead_id = f"lead_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    lead_doc = {
        "lead_id": lead_id,
        **lead.model_dump(),
        "stage": LeadStage.NEW,
        "ai_score": None,
        "ai_summary": None,
        "churn_risk": None,
        "last_contact_date": None,
        "owner_id": user.user_id,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    await db.leads.insert_one(lead_doc)
    await log_activity(user.user_id, ActivityType.NOTE, f"Created lead: {lead.name}", lead_id=lead_id)
    
    # Send welcome email to new lead (in background)
    if lead.email:
        background_tasks.add_task(send_lead_welcome_email, lead_doc)
    
    return Lead(**{**lead_doc, "created_at": now, "updated_at": now})

@api_router.get("/leads/export")
async def export_leads(user: User = Depends(require_active)):
    """Export leads as JSON - restricted to Admin/Manager/Rep"""
    if user.role not in CAN_EXPORT:
        raise HTTPException(status_code=403, detail="Export not allowed for your role")
    query = {}
    if user.role == UserRole.REP:
        query["owner_id"] = user.user_id
    leads_list = await db.leads.find(query, {"_id": 0}).to_list(10000)
    await log_audit(user.user_id, user.name, "exported", "leads", details=f"Exported {len(leads_list)} leads")
    return leads_list

@api_router.get("/leads/{lead_id}", response_model=Lead)
async def get_lead(lead_id: str, user: User = Depends(get_current_user)):
    lead = await db.leads.find_one({"lead_id": lead_id}, {"_id": 0})
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead

@api_router.put("/leads/{lead_id}", response_model=Lead)
async def update_lead(lead_id: str, update: LeadUpdate, user: User = Depends(get_current_user)):
    lead = await db.leads.find_one({"lead_id": lead_id}, {"_id": 0})
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    if "stage" in update_data and update_data["stage"] != lead.get("stage"):
        await log_activity(
            user.user_id, 
            ActivityType.STAGE_CHANGE, 
            f"Lead stage changed: {lead.get('stage')} → {update_data['stage']}", 
            lead_id=lead_id
        )
    
    await db.leads.update_one({"lead_id": lead_id}, {"$set": update_data})
    
    updated_lead = await db.leads.find_one({"lead_id": lead_id}, {"_id": 0})
    return updated_lead

@api_router.delete("/leads/{lead_id}")
async def delete_lead(lead_id: str, user: User = Depends(require_active)):
    if user.role not in CAN_DELETE:
        raise HTTPException(status_code=403, detail="Delete not allowed for your role")
    result = await db.leads.delete_one({"lead_id": lead_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Lead not found")
    await log_audit(user.user_id, user.name, "deleted", "lead", lead_id)
    return {"message": "Lead deleted"}

@api_router.post("/leads/bulk-assign")
async def bulk_assign_leads(request: Request, user: User = Depends(get_current_user)):
    """Bulk assign multiple leads to a team member"""
    data = await request.json()
    lead_ids = data.get("lead_ids", [])
    assign_to = data.get("assigned_to")
    if not lead_ids or not assign_to:
        raise HTTPException(status_code=400, detail="lead_ids and assigned_to required")
    result = await db.leads.update_many(
        {"lead_id": {"$in": lead_ids}},
        {"$set": {"assigned_to": assign_to, "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    return {"message": f"{result.modified_count} leads assigned", "modified_count": result.modified_count}

@api_router.post("/leads/import")
async def import_leads(request: Request, user: User = Depends(get_current_user)):
    """Import leads from JSON array"""
    data = await request.json()
    leads_data = data.get("leads", [])
    if not leads_data:
        raise HTTPException(status_code=400, detail="No leads provided")
    now = datetime.now(timezone.utc).isoformat()
    imported = 0
    for ld in leads_data:
        if not ld.get("name"):
            continue
        doc = {
            "lead_id": f"lead_{uuid.uuid4().hex[:12]}",
            "name": ld["name"],
            "email": ld.get("email"),
            "phone": ld.get("phone"),
            "company": ld.get("company"),
            "source": ld.get("source"),
            "notes": ld.get("notes"),
            "stage": ld.get("stage", "new"),
            "estimated_value": float(ld.get("estimated_value", 0)),
            "gender": ld.get("gender"),
            "social_links": ld.get("social_links"),
            "social_handles": ld.get("social_handles"),
            "preferences": ld.get("preferences"),
            "ai_score": None,
            "ai_summary": None,
            "churn_risk": None,
            "last_contact_date": None,
            "owner_id": user.user_id,
            "assigned_to": None,
            "created_at": now,
            "updated_at": now,
        }
        await db.leads.insert_one(doc)
        imported += 1
    return {"message": f"{imported} leads imported", "imported_count": imported}

# ============== COMPANY ROUTES ==============

class CompanyCreate(BaseModel):
    name: str
    industry: Optional[str] = None
    website: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    social_links: Optional[List[Dict[str, str]]] = None
    additional_features: Optional[str] = None
    status: str = "active"

class CompanyUpdate(BaseModel):
    name: Optional[str] = None
    industry: Optional[str] = None
    website: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    social_links: Optional[List[Dict[str, str]]] = None
    additional_features: Optional[str] = None
    status: Optional[str] = None

@api_router.post("/companies")
async def create_company(company: CompanyCreate, user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "company_id": f"comp_{uuid.uuid4().hex[:12]}",
        "name": company.name,
        "industry": company.industry,
        "website": company.website,
        "phone": company.phone,
        "email": company.email,
        "social_links": company.social_links,
        "additional_features": company.additional_features,
        "status": company.status,
        "owner_id": user.user_id,
        "created_at": now,
        "updated_at": now,
    }
    await db.companies.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api_router.get("/companies")
async def get_companies(user: User = Depends(get_current_user)):
    """Get all companies"""
    companies_list = await db.companies.find({}, {"_id": 0}).sort("name", 1).to_list(1000)
    return companies_list

@api_router.get("/companies/names")
async def get_company_names(user: User = Depends(get_current_user)):
    """Get unique company names for autocomplete (from companies collection + leads + contacts)"""
    db_companies = await db.companies.distinct("name")
    lead_companies = await db.leads.distinct("company")
    contact_companies = await db.contacts.distinct("company")
    all_names = sorted(set(c for c in (db_companies + lead_companies + contact_companies) if c))
    return all_names

@api_router.get("/companies/{company_id}")
async def get_company(company_id: str, user: User = Depends(get_current_user)):
    comp = await db.companies.find_one({"company_id": company_id}, {"_id": 0})
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")
    return comp

@api_router.put("/companies/{company_id}")
async def update_company(company_id: str, update: CompanyUpdate, user: User = Depends(get_current_user)):
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.companies.update_one({"company_id": company_id}, {"$set": update_data})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Company not found")
    return await db.companies.find_one({"company_id": company_id}, {"_id": 0})

@api_router.delete("/companies/{company_id}")
async def delete_company(company_id: str, user: User = Depends(get_current_user)):
    result = await db.companies.delete_one({"company_id": company_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Company not found")
    return {"message": "Company deleted"}

@api_router.post("/companies/import")
async def import_companies(request: Request, user: User = Depends(get_current_user)):
    data = await request.json()
    companies_data = data.get("companies", [])
    if not companies_data:
        raise HTTPException(status_code=400, detail="No companies provided")
    now = datetime.now(timezone.utc).isoformat()
    imported = 0
    for c in companies_data:
        if not c.get("name"):
            continue
        doc = {
            "company_id": f"comp_{uuid.uuid4().hex[:12]}",
            "name": c["name"],
            "industry": c.get("industry"),
            "website": c.get("website"),
            "phone": c.get("phone"),
            "email": c.get("email"),
            "social_links": c.get("social_links"),
            "additional_features": c.get("additional_features"),
            "status": c.get("status", "active"),
            "owner_id": user.user_id,
            "created_at": now,
            "updated_at": now,
        }
        await db.companies.insert_one(doc)
        imported += 1
    return {"message": f"{imported} companies imported", "imported_count": imported}

@api_router.get("/companies/export/all")
async def export_companies(user: User = Depends(get_current_user)):
    companies_list = await db.companies.find({}, {"_id": 0}).to_list(10000)
    return companies_list

# ============== CONTACT ROUTES ==============

@api_router.get("/contacts", response_model=List[Contact])
async def get_contacts(user: User = Depends(get_current_user)):
    query = {}
    if user.role == UserRole.REP:
        query["owner_id"] = user.user_id
    
    contacts = await db.contacts.find(query, {"_id": 0}).to_list(1000)
    return contacts

@api_router.get("/contacts/export")
async def export_contacts(user: User = Depends(get_current_user)):
    """Export contacts as JSON (frontend converts to CSV)"""
    query = {}
    if user.role == UserRole.REP:
        query["owner_id"] = user.user_id
    contacts = await db.contacts.find(query, {"_id": 0}).to_list(10000)
    return contacts

@api_router.post("/contacts/import")
async def import_contacts(request: Request, user: User = Depends(get_current_user)):
    """Import contacts from JSON array"""
    data = await request.json()
    contacts_data = data.get("contacts", [])
    if not contacts_data:
        raise HTTPException(status_code=400, detail="No contacts provided")
    
    now = datetime.now(timezone.utc).isoformat()
    imported = 0
    for c in contacts_data:
        if not c.get("name"):
            continue
        doc = {
            "contact_id": f"contact_{uuid.uuid4().hex[:12]}",
            "name": c["name"],
            "email": c.get("email"),
            "phone": c.get("phone"),
            "company": c.get("company"),
            "position": c.get("position"),
            "address": c.get("address"),
            "notes": c.get("notes"),
            "tags": c.get("tags", []),
            "social_links": c.get("social_links"),
            "social_handles": c.get("social_handles"),
            "preferences": c.get("preferences"),
            "loyalty_points": 0,
            "loyalty_tier": LoyaltyTier.BRONZE,
            "last_interaction": None,
            "owner_id": user.user_id,
            "created_at": now,
            "updated_at": now,
        }
        await db.contacts.insert_one(doc)
        imported += 1
    
    return {"message": f"{imported} contacts imported", "imported_count": imported}

@api_router.post("/contacts", response_model=Contact)
async def create_contact(contact: ContactCreate, user: User = Depends(get_current_user)):
    contact_id = f"contact_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    contact_doc = {
        "contact_id": contact_id,
        **contact.model_dump(),
        "loyalty_points": 0,
        "loyalty_tier": LoyaltyTier.BRONZE,
        "last_interaction": None,
        "owner_id": user.user_id,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    await db.contacts.insert_one(contact_doc)
    return Contact(**{**contact_doc, "created_at": now, "updated_at": now})

@api_router.get("/contacts/{contact_id}", response_model=Contact)
async def get_contact(contact_id: str, user: User = Depends(get_current_user)):
    contact = await db.contacts.find_one({"contact_id": contact_id}, {"_id": 0})
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact

@api_router.get("/contacts/{contact_id}/360")
async def get_contact_360(contact_id: str, user: User = Depends(get_current_user)):
    contact = await db.contacts.find_one({"contact_id": contact_id}, {"_id": 0})
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    activities = await db.activities.find(
        {"related_contact_id": contact_id}, 
        {"_id": 0}
    ).sort("created_at", -1).to_list(50)
    
    deals = await db.deals.find({"contact_id": contact_id}, {"_id": 0}).to_list(100)
    tasks = await db.tasks.find({"related_contact_id": contact_id}, {"_id": 0}).to_list(100)
    loyalty_history = await db.loyalty_transactions.find(
        {"contact_id": contact_id}, {"_id": 0}
    ).sort("created_at", -1).to_list(50)
    
    return {
        "contact": contact,
        "activities": activities,
        "deals": deals,
        "tasks": tasks,
        "loyalty_history": loyalty_history
    }

@api_router.put("/contacts/{contact_id}", response_model=Contact)
async def update_contact(contact_id: str, update: ContactUpdate, background_tasks: BackgroundTasks, user: User = Depends(get_current_user)):
    contact = await db.contacts.find_one({"contact_id": contact_id}, {"_id": 0})
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    await db.contacts.update_one({"contact_id": contact_id}, {"$set": update_data})
    
    updated_contact = await db.contacts.find_one({"contact_id": contact_id}, {"_id": 0})
    
    # Send update notification email (in background)
    if updated_contact.get("email") and len(update_data) > 1:  # More than just updated_at
        background_tasks.add_task(send_contact_update_email, updated_contact, update_data)
    
    return updated_contact

@api_router.delete("/contacts/{contact_id}")
async def delete_contact(contact_id: str, user: User = Depends(get_current_user)):
    result = await db.contacts.delete_one({"contact_id": contact_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Contact not found")
    return {"message": "Contact deleted"}

# ============== DEAL ROUTES ==============

@api_router.get("/deals", response_model=List[Deal])
async def get_deals(user: User = Depends(get_current_user)):
    query = {}
    if user.role == UserRole.REP:
        query["owner_id"] = user.user_id
    
    deals = await db.deals.find(query, {"_id": 0}).to_list(1000)
    return deals

@api_router.post("/deals", response_model=Deal)
async def create_deal(deal: DealCreate, user: User = Depends(get_current_user)):
    deal_id = f"deal_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    deal_doc = {
        "deal_id": deal_id,
        **deal.model_dump(),
        "stage": DealStage.DISCOVERY,
        "probability": 20,
        "actual_close_date": None,
        "owner_id": user.user_id,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    if deal_doc.get("expected_close_date"):
        deal_doc["expected_close_date"] = deal_doc["expected_close_date"].isoformat()
    
    await db.deals.insert_one(deal_doc)
    await log_activity(user.user_id, ActivityType.NOTE, f"Created deal: {deal.name}", deal_id=deal_id)
    
    return Deal(**{**deal_doc, "created_at": now, "updated_at": now, "expected_close_date": deal.expected_close_date})

@api_router.get("/deals/{deal_id}", response_model=Deal)
async def get_deal(deal_id: str, user: User = Depends(get_current_user)):
    deal = await db.deals.find_one({"deal_id": deal_id}, {"_id": 0})
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    return deal

@api_router.put("/deals/{deal_id}", response_model=Deal)
async def update_deal(deal_id: str, update: DealUpdate, user: User = Depends(get_current_user)):
    deal = await db.deals.find_one({"deal_id": deal_id}, {"_id": 0})
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    if "stage" in update_data:
        stage_probability = {
            DealStage.DISCOVERY: 20,
            DealStage.PROPOSAL: 40,
            DealStage.NEGOTIATION: 60,
            DealStage.CLOSED_WON: 100,
            DealStage.CLOSED_LOST: 0
        }
        update_data["probability"] = stage_probability.get(update_data["stage"], 20)
        
        if update_data["stage"] in [DealStage.CLOSED_WON, DealStage.CLOSED_LOST]:
            update_data["actual_close_date"] = datetime.now(timezone.utc).isoformat()
        
        if update_data["stage"] != deal.get("stage"):
            await log_activity(
                user.user_id,
                ActivityType.STAGE_CHANGE,
                f"Deal stage changed: {deal.get('stage')} → {update_data['stage']}",
                deal_id=deal_id
            )
            
            # Award loyalty points on won deals
            if update_data["stage"] == DealStage.CLOSED_WON and deal.get("contact_id"):
                points = int(deal.get("value", 0) / 100)
                await add_loyalty_points(deal["contact_id"], points, f"Deal won: {deal.get('name')}")
    
    if "expected_close_date" in update_data and update_data["expected_close_date"]:
        update_data["expected_close_date"] = update_data["expected_close_date"].isoformat()
    
    await db.deals.update_one({"deal_id": deal_id}, {"$set": update_data})
    
    updated_deal = await db.deals.find_one({"deal_id": deal_id}, {"_id": 0})
    return updated_deal

@api_router.delete("/deals/{deal_id}")
async def delete_deal(deal_id: str, user: User = Depends(get_current_user)):
    result = await db.deals.delete_one({"deal_id": deal_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Deal not found")
    return {"message": "Deal deleted"}

# ============== TASK ROUTES ==============

@api_router.get("/tasks", response_model=List[Task])
async def get_tasks(user: User = Depends(get_current_user)):
    query = {"$or": [{"owner_id": user.user_id}, {"assigned_to": user.user_id}]}
    tasks = await db.tasks.find(query, {"_id": 0}).to_list(1000)
    return tasks

@api_router.post("/tasks", response_model=Task)
async def create_task(task: TaskCreate, user: User = Depends(get_current_user)):
    task_id = f"task_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    task_doc = {
        "task_id": task_id,
        **task.model_dump(),
        "status": TaskStatus.TODO,
        "owner_id": user.user_id,
        "reminder_sent": False,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    }
    
    if task_doc.get("due_date"):
        task_doc["due_date"] = task_doc["due_date"].isoformat()
    if task_doc.get("reminder_at"):
        task_doc["reminder_at"] = task_doc["reminder_at"].isoformat()
    
    await db.tasks.insert_one(task_doc)
    
    return Task(**{**task_doc, "created_at": now, "updated_at": now, "due_date": task.due_date, "reminder_at": task.reminder_at})

@api_router.get("/tasks/{task_id}", response_model=Task)
async def get_task(task_id: str, user: User = Depends(get_current_user)):
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@api_router.put("/tasks/{task_id}", response_model=Task)
async def update_task(task_id: str, update: TaskUpdate, user: User = Depends(get_current_user)):
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    if "due_date" in update_data and update_data["due_date"]:
        update_data["due_date"] = update_data["due_date"].isoformat()
    if "reminder_at" in update_data and update_data["reminder_at"]:
        update_data["reminder_at"] = update_data["reminder_at"].isoformat()
    
    await db.tasks.update_one({"task_id": task_id}, {"$set": update_data})
    
    updated_task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    return updated_task

@api_router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, user: User = Depends(get_current_user)):
    result = await db.tasks.delete_one({"task_id": task_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"message": "Task deleted"}

# ============== ACTIVITY ROUTES ==============

@api_router.get("/activities", response_model=List[Activity])
async def get_activities(user: User = Depends(get_current_user), limit: int = 50):
    activities = await db.activities.find(
        {"user_id": user.user_id}, 
        {"_id": 0}
    ).sort("created_at", -1).to_list(limit)
    return activities

@api_router.post("/activities", response_model=Activity)
async def create_activity(activity: ActivityCreate, user: User = Depends(get_current_user)):
    result = await log_activity(
        user.user_id,
        activity.type,
        activity.title,
        activity.description,
        activity.related_lead_id,
        activity.related_contact_id,
        activity.related_deal_id
    )
    return result

# ============== UNIFIED INBOX ROUTES ==============

class InboxMessage(BaseModel):
    message_id: str
    channel: str  # email, sms, whatsapp
    direction: str  # inbound, outbound
    contact_id: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    lead_id: Optional[str] = None
    subject: Optional[str] = None
    content: str
    status: str = "delivered"  # delivered, read, failed
    created_at: datetime
    user_id: str

class InboxReplyRequest(BaseModel):
    channel: str
    to: str
    content: str
    subject: Optional[str] = None
    contact_id: Optional[str] = None
    lead_id: Optional[str] = None

@api_router.get("/inbox/messages")
async def get_inbox_messages(
    user: User = Depends(get_current_user),
    channel: Optional[str] = None,
    contact_id: Optional[str] = None,
    limit: int = 100
):
    """Get unified inbox messages from all channels"""
    query = {"user_id": user.user_id}
    
    if channel:
        query["type"] = channel
    else:
        query["type"] = {"$in": ["email", "sms", "whatsapp"]}
    
    if contact_id:
        query["related_contact_id"] = contact_id
    
    # Get activities that are communications
    activities = await db.activities.find(query, {"_id": 0}).sort("created_at", -1).to_list(limit)
    
    # Also get from inbox_messages collection for inbound messages
    inbox_query = {}
    if user.role == UserRole.REP:
        inbox_query["user_id"] = user.user_id
    if channel:
        inbox_query["channel"] = channel
    if contact_id:
        inbox_query["contact_id"] = contact_id
    
    inbox_messages = await db.inbox_messages.find(inbox_query, {"_id": 0}).sort("created_at", -1).to_list(limit)
    
    # Merge and sort all messages
    all_messages = []
    
    # Convert activities to inbox format
    for act in activities:
        msg = {
            "message_id": act.get("activity_id"),
            "channel": act.get("type"),
            "direction": "outbound",
            "contact_id": act.get("related_contact_id"),
            "lead_id": act.get("related_lead_id"),
            "subject": act.get("title"),
            "content": act.get("description") or act.get("title"),
            "status": "delivered",
            "created_at": act.get("created_at"),
            "user_id": act.get("user_id")
        }
        all_messages.append(msg)
    
    # Add inbox messages
    for msg in inbox_messages:
        all_messages.append(msg)
    
    # Sort by created_at descending
    all_messages.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    
    # Enrich with contact/lead info
    for msg in all_messages[:limit]:
        if msg.get("contact_id"):
            contact = await db.contacts.find_one({"contact_id": msg["contact_id"]}, {"_id": 0, "name": 1, "email": 1, "phone": 1})
            if contact:
                msg["contact_name"] = contact.get("name")
                msg["contact_email"] = contact.get("email")
                msg["contact_phone"] = contact.get("phone")
        elif msg.get("lead_id"):
            lead = await db.leads.find_one({"lead_id": msg["lead_id"]}, {"_id": 0, "name": 1, "email": 1, "phone": 1})
            if lead:
                msg["contact_name"] = lead.get("name")
                msg["contact_email"] = lead.get("email")
                msg["contact_phone"] = lead.get("phone")
    
    return all_messages[:limit]

@api_router.get("/inbox/conversations/{contact_id}")
async def get_conversation(contact_id: str, user: User = Depends(get_current_user)):
    """Get all messages for a specific contact (conversation thread)"""
    # Get contact info
    contact = await db.contacts.find_one({"contact_id": contact_id}, {"_id": 0})
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    # Get all activities for this contact
    activities = await db.activities.find(
        {"related_contact_id": contact_id, "type": {"$in": ["email", "sms", "whatsapp"]}},
        {"_id": 0}
    ).sort("created_at", 1).to_list(500)
    
    # Get inbox messages for this contact
    inbox_messages = await db.inbox_messages.find(
        {"contact_id": contact_id},
        {"_id": 0}
    ).sort("created_at", 1).to_list(500)
    
    # Combine and format
    messages = []
    
    for act in activities:
        messages.append({
            "id": act.get("activity_id"),
            "channel": act.get("type"),
            "direction": "outbound",
            "content": act.get("description") or act.get("title"),
            "subject": act.get("title") if act.get("type") == "email" else None,
            "created_at": act.get("created_at"),
            "status": "delivered"
        })
    
    for msg in inbox_messages:
        messages.append({
            "id": msg.get("message_id"),
            "channel": msg.get("channel"),
            "direction": msg.get("direction", "inbound"),
            "content": msg.get("content"),
            "subject": msg.get("subject"),
            "created_at": msg.get("created_at"),
            "status": msg.get("status", "delivered")
        })
    
    # Sort by timestamp
    messages.sort(key=lambda x: x.get("created_at", ""))
    
    return {
        "contact": contact,
        "messages": messages
    }

@api_router.post("/inbox/reply")
async def send_inbox_reply(reply: InboxReplyRequest, user: User = Depends(get_current_user)):
    """Send a reply from the unified inbox"""
    if reply.channel == "email":
        # Get recipient name
        recipient_name = "Customer"
        if reply.contact_id:
            contact = await db.contacts.find_one({"contact_id": reply.contact_id}, {"_id": 0})
            if contact:
                recipient_name = contact.get("name", "Customer")
        
        result = await send_brevo_email(
            to_email=reply.to,
            to_name=recipient_name,
            subject=reply.subject or "Message from GlobalOutsource Hub",
            html_content=reply.content
        )
        
        if result:
            await log_activity(
                user.user_id,
                ActivityType.EMAIL,
                reply.subject or "Email sent",
                reply.content[:200],
                contact_id=reply.contact_id,
                lead_id=reply.lead_id
            )
            return {"success": True, "channel": "email", "message_id": result.message_id}
        else:
            raise HTTPException(status_code=500, detail="Failed to send email")
    
    elif reply.channel == "sms":
        account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
        auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
        twilio_number = os.environ.get("TWILIO_PHONE_NUMBER")
        
        if not all([account_sid, auth_token, twilio_number]):
            raise HTTPException(status_code=500, detail="SMS not configured")
        
        from twilio.rest import Client
        client = Client(account_sid, auth_token)
        
        message = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: client.messages.create(
                from_=twilio_number,
                to=reply.to,
                body=reply.content
            )
        )
        
        await log_activity(
            user.user_id,
            ActivityType.SMS,
            f"SMS to {reply.to}",
            reply.content[:200],
            contact_id=reply.contact_id,
            lead_id=reply.lead_id
        )
        
        return {"success": True, "channel": "sms", "message_id": message.sid}
    
    elif reply.channel == "whatsapp":
        account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
        auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
        twilio_wa_number = os.environ.get("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")
        
        if not all([account_sid, auth_token]):
            raise HTTPException(status_code=500, detail="WhatsApp not configured")
        
        from twilio.rest import Client
        client = Client(account_sid, auth_token)
        
        to_number = reply.to if reply.to.startswith("whatsapp:") else f"whatsapp:{reply.to}"
        
        message = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: client.messages.create(
                from_=twilio_wa_number,
                to=to_number,
                body=reply.content
            )
        )
        
        await log_activity(
            user.user_id,
            ActivityType.WHATSAPP,
            f"WhatsApp to {reply.to}",
            reply.content[:200],
            contact_id=reply.contact_id,
            lead_id=reply.lead_id
        )
        
        return {"success": True, "channel": "whatsapp", "message_id": message.sid}
    
    else:
        raise HTTPException(status_code=400, detail="Invalid channel")

@api_router.post("/inbox/webhook/twilio")
async def twilio_webhook(request: Request):
    """Webhook to receive inbound SMS/WhatsApp messages from Twilio"""
    form_data = await request.form()
    
    from_number = form_data.get("From", "")
    body = form_data.get("Body", "")
    message_sid = form_data.get("MessageSid", "")
    
    # Determine channel
    channel = "whatsapp" if "whatsapp:" in from_number else "sms"
    clean_number = from_number.replace("whatsapp:", "")
    
    # Try to find contact by phone
    contact = await db.contacts.find_one({"phone": {"$regex": clean_number[-10:]}}, {"_id": 0})
    
    # Store inbound message
    inbox_message = {
        "message_id": f"inbox_{uuid.uuid4().hex[:12]}",
        "channel": channel,
        "direction": "inbound",
        "contact_id": contact.get("contact_id") if contact else None,
        "contact_name": contact.get("name") if contact else None,
        "contact_phone": clean_number,
        "content": body,
        "status": "received",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "user_id": contact.get("owner_id") if contact else None,
        "twilio_sid": message_sid
    }
    
    await db.inbox_messages.insert_one(inbox_message)
    
    return {"status": "received"}

# ============== DASHBOARD/ANALYTICS ROUTES ==============

@api_router.get("/dashboard/stats")
async def get_dashboard_stats(user: User = Depends(get_current_user)):
    query = {}
    if user.role == UserRole.REP:
        query["owner_id"] = user.user_id
    
    leads = await db.leads.find(query, {"_id": 0}).to_list(1000)
    lead_stages = {}
    total_lead_value = 0
    for lead in leads:
        stage = lead.get("stage", "new")
        lead_stages[stage] = lead_stages.get(stage, 0) + 1
        total_lead_value += lead.get("estimated_value", 0)
    
    deals = await db.deals.find(query, {"_id": 0}).to_list(1000)
    deal_stages = {}
    pipeline_value = 0
    won_value = 0
    lost_value = 0
    won_count = 0
    lost_count = 0
    
    for deal in deals:
        stage = deal.get("stage", "discovery")
        deal_stages[stage] = deal_stages.get(stage, 0) + 1
        value = deal.get("value", 0)
        
        if stage == DealStage.CLOSED_WON:
            won_value += value
            won_count += 1
        elif stage == DealStage.CLOSED_LOST:
            lost_value += value
            lost_count += 1
        else:
            pipeline_value += value * (deal.get("probability", 20) / 100)
    
    total_closed = won_count + lost_count
    win_rate = (won_count / total_closed * 100) if total_closed > 0 else 0
    
    tasks = await db.tasks.find(query if user.role == UserRole.REP else {}, {"_id": 0}).to_list(1000)
    overdue_tasks = 0
    pending_tasks = 0
    completed_tasks = 0
    now = datetime.now(timezone.utc)
    
    for task in tasks:
        status = task.get("status", "todo")
        if status == TaskStatus.COMPLETED:
            completed_tasks += 1
        elif status in [TaskStatus.TODO, TaskStatus.IN_PROGRESS]:
            pending_tasks += 1
            due_date = task.get("due_date")
            if due_date:
                if isinstance(due_date, str):
                    due_date = datetime.fromisoformat(due_date.replace("Z", "+00:00"))
                if due_date.tzinfo is None:
                    due_date = due_date.replace(tzinfo=timezone.utc)
                if due_date < now:
                    overdue_tasks += 1
    
    recent_activities = await db.activities.find(
        {"user_id": user.user_id} if user.role == UserRole.REP else {},
        {"_id": 0}
    ).sort("created_at", -1).to_list(10)
    
    return {
        "leads": {
            "total": len(leads),
            "by_stage": lead_stages,
            "total_value": total_lead_value
        },
        "deals": {
            "total": len(deals),
            "by_stage": deal_stages,
            "pipeline_value": pipeline_value,
            "won_value": won_value,
            "lost_value": lost_value,
            "win_rate": round(win_rate, 1)
        },
        "tasks": {
            "total": len(tasks),
            "pending": pending_tasks,
            "overdue": overdue_tasks,
            "completed": completed_tasks
        },
        "contacts": {
            "total": await db.contacts.count_documents(query)
        },
        "recent_activities": recent_activities
    }

@api_router.get("/dashboard/pipeline")
async def get_pipeline_data(user: User = Depends(get_current_user)):
    query = {}
    if user.role == UserRole.REP:
        query["owner_id"] = user.user_id
    
    deals = await db.deals.find(query, {"_id": 0}).to_list(1000)
    
    stages = [
        {"id": DealStage.DISCOVERY, "name": "Discovery", "deals": [], "value": 0},
        {"id": DealStage.PROPOSAL, "name": "Proposal", "deals": [], "value": 0},
        {"id": DealStage.NEGOTIATION, "name": "Negotiation", "deals": [], "value": 0},
        {"id": DealStage.CLOSED_WON, "name": "Closed Won", "deals": [], "value": 0},
        {"id": DealStage.CLOSED_LOST, "name": "Closed Lost", "deals": [], "value": 0},
    ]
    
    for deal in deals:
        for stage in stages:
            if deal.get("stage") == stage["id"]:
                stage["deals"].append(deal)
                stage["value"] += deal.get("value", 0)
                break
    
    return stages

@api_router.get("/dashboard/team-performance")
async def get_team_performance(user: User = Depends(get_current_user)):
    if user.role == UserRole.REP:
        raise HTTPException(status_code=403, detail="Access denied")
    
    users = await db.users.find({}, {"_id": 0}).to_list(100)
    
    performance = []
    for u in users:
        user_deals = await db.deals.find({"owner_id": u["user_id"]}, {"_id": 0}).to_list(1000)
        
        won = sum(1 for d in user_deals if d.get("stage") == DealStage.CLOSED_WON)
        lost = sum(1 for d in user_deals if d.get("stage") == DealStage.CLOSED_LOST)
        revenue = sum(d.get("value", 0) for d in user_deals if d.get("stage") == DealStage.CLOSED_WON)
        pipeline = sum(d.get("value", 0) * (d.get("probability", 0) / 100) for d in user_deals if d.get("stage") not in [DealStage.CLOSED_WON, DealStage.CLOSED_LOST])
        
        total_closed = won + lost
        win_rate = (won / total_closed * 100) if total_closed > 0 else 0
        
        performance.append({
            "user_id": u["user_id"],
            "name": u.get("name", "Unknown"),
            "email": u.get("email"),
            "picture": u.get("picture"),
            "role": u.get("role", "sales"),
            "deals_won": won,
            "deals_lost": lost,
            "win_rate": round(win_rate, 1),
            "revenue": revenue,
            "pipeline_value": pipeline,
            "total_deals": len(user_deals)
        })
    
    return sorted(performance, key=lambda x: x["revenue"], reverse=True)

# ============== AI ROUTES ==============

@api_router.post("/ai/score-lead/{lead_id}")
async def ai_score_lead(lead_id: str, user: User = Depends(get_current_user)):
    lead = await db.leads.find_one({"lead_id": lead_id}, {"_id": 0})
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    
    activities = await db.activities.find({"related_lead_id": lead_id}, {"_id": 0}).to_list(50)
    
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"lead_score_{lead_id}",
            system_message="""You are a sales intelligence AI. Analyze lead data and provide:
1. A score from 0-100 indicating likelihood to close
2. A churn_risk score from 0-100 (for existing leads)
3. A brief summary of key factors
4. Recommended next actions

Return JSON: {"score": number, "churn_risk": number, "summary": string, "next_actions": [string]}"""
        ).with_model("anthropic", "claude-sonnet-4-5-20250929")
        
        lead_info = f"""
Lead: {lead.get('name')}
Company: {lead.get('company', 'Unknown')}
Email: {lead.get('email', 'Not provided')}
Phone: {lead.get('phone', 'Not provided')}
Source: {lead.get('source', 'Unknown')}
Value: ${lead.get('estimated_value', 0):,.2f}
Stage: {lead.get('stage')}
Notes: {lead.get('notes', 'None')}
Days since created: {(datetime.now(timezone.utc) - datetime.fromisoformat(lead.get('created_at', datetime.now(timezone.utc).isoformat()).replace('Z', '+00:00'))).days}
Activities: {len(activities)}

Recent Activities:
"""
        for act in activities[:10]:
            lead_info += f"- {act.get('type')}: {act.get('title')}\n"
        
        response = await chat.send_message(UserMessage(text=lead_info))
        
        json_match = re.search(r'\{[^}]+\}', response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            score = result.get("score", 50)
            churn_risk = result.get("churn_risk", 30)
            summary = result.get("summary", "Analysis complete.")
            next_actions = result.get("next_actions", [])
        else:
            score = 50
            churn_risk = 30
            summary = response[:500]
            next_actions = []
        
        await db.leads.update_one(
            {"lead_id": lead_id},
            {"$set": {
                "ai_score": score,
                "churn_risk": churn_risk,
                "ai_summary": summary,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        return {"score": score, "churn_risk": churn_risk, "summary": summary, "next_actions": next_actions}
        
    except Exception as e:
        logging.error(f"AI scoring error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

@api_router.post("/ai/summarize-contact/{contact_id}")
async def ai_summarize_contact(contact_id: str, user: User = Depends(get_current_user)):
    contact = await db.contacts.find_one({"contact_id": contact_id}, {"_id": 0})
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    activities = await db.activities.find(
        {"related_contact_id": contact_id}, {"_id": 0}
    ).sort("created_at", -1).to_list(50)
    
    deals = await db.deals.find({"contact_id": contact_id}, {"_id": 0}).to_list(100)
    
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"contact_summary_{contact_id}",
            system_message="You are a CRM assistant. Summarize the relationship with this contact, highlighting key interactions and opportunities. Also suggest next steps."
        ).with_model("anthropic", "claude-sonnet-4-5-20250929")
        
        contact_info = f"""
Contact: {contact.get('name')}
Company: {contact.get('company', 'Unknown')}
Position: {contact.get('position', 'Unknown')}
Tags: {', '.join(contact.get('tags', []))}
Loyalty Tier: {contact.get('loyalty_tier', 'bronze')}
Loyalty Points: {contact.get('loyalty_points', 0)}

Deals ({len(deals)} total):
"""
        for deal in deals[:5]:
            contact_info += f"- {deal.get('name')}: ${deal.get('value', 0):,.2f} ({deal.get('stage')})\n"
        
        contact_info += f"\nRecent Activities ({len(activities)} total):\n"
        for act in activities[:10]:
            contact_info += f"- {act.get('type')}: {act.get('title')}\n"
        
        response = await chat.send_message(UserMessage(text=contact_info))
        
        return {"summary": response}
        
    except Exception as e:
        logging.error(f"AI summary error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

@api_router.post("/ai/voice-query")
async def ai_voice_query(request: VoiceQueryRequest, user: User = Depends(get_current_user)):
    """Process natural language voice queries"""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        # Get context data
        leads = await db.leads.find({"owner_id": user.user_id}, {"_id": 0}).to_list(100)
        contacts = await db.contacts.find({"owner_id": user.user_id}, {"_id": 0}).to_list(100)
        deals = await db.deals.find({"owner_id": user.user_id}, {"_id": 0}).to_list(100)
        tasks = await db.tasks.find(
            {"$or": [{"owner_id": user.user_id}, {"assigned_to": user.user_id}]},
            {"_id": 0}
        ).to_list(100)
        
        context = f"""
User's CRM Data:
- {len(leads)} leads
- {len(contacts)} contacts  
- {len(deals)} deals
- {len(tasks)} tasks

Lead Summary: {json.dumps([{"name": ld.get("name"), "company": ld.get("company"), "value": ld.get("estimated_value"), "stage": ld.get("stage")} for ld in leads[:20]])}

Deal Summary: {json.dumps([{"name": d.get("name"), "value": d.get("value"), "stage": d.get("stage")} for d in deals[:20]])}

Task Summary: {json.dumps([{"title": t.get("title"), "due_date": t.get("due_date"), "priority": t.get("priority"), "status": t.get("status")} for t in tasks[:20]])}
"""
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"voice_query_{user.user_id}",
            system_message=f"""You are a CRM voice assistant. Answer questions about the user's sales data naturally and helpfully.
Current date: {datetime.now().strftime('%Y-%m-%d')}
User: {user.name}

{context}

Provide concise, actionable responses. If asked to show specific data, format it clearly."""
        ).with_model("anthropic", "claude-sonnet-4-5-20250929")
        
        response = await chat.send_message(UserMessage(text=request.query))
        
        return {"response": response, "query": request.query}
        
    except Exception as e:
        logging.error(f"Voice query error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

@api_router.post("/ai/auto-update")
async def ai_auto_update(text: str, user: User = Depends(get_current_user)):
    """Agentic AI: Auto-update records based on email/meeting content"""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"auto_update_{uuid.uuid4().hex[:8]}",
            system_message="""Analyze this text (email/meeting notes) and extract actionable updates for a CRM.
Return JSON: {
    "contact_updates": [{"email": string, "updates": {"company": string, "position": string, "notes": string}}],
    "new_tasks": [{"title": string, "due_date": string, "priority": string}],
    "lead_updates": [{"email": string, "stage_change": string, "notes": string}],
    "summary": string
}
Only include fields that should be updated based on the text."""
        ).with_model("anthropic", "claude-sonnet-4-5-20250929")
        
        response = await chat.send_message(UserMessage(text=text))
        
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            updates = json.loads(json_match.group())
            
            # Apply contact updates
            for cu in updates.get("contact_updates", []):
                if cu.get("email"):
                    await db.contacts.update_one(
                        {"email": cu["email"]},
                        {"$set": cu.get("updates", {})}
                    )
            
            # Create tasks
            for task in updates.get("new_tasks", []):
                task_doc = {
                    "task_id": f"task_{uuid.uuid4().hex[:12]}",
                    "title": task.get("title"),
                    "description": "Auto-created from AI analysis",
                    "priority": task.get("priority", "medium"),
                    "status": TaskStatus.TODO,
                    "is_automated": True,
                    "owner_id": user.user_id,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }
                await db.tasks.insert_one(task_doc)
            
            return updates
        
        return {"error": "Could not parse AI response"}
        
    except Exception as e:
        logging.error(f"Auto-update error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

@api_router.post("/ai/draft-email/{lead_id}")
async def ai_draft_email(lead_id: str, user: User = Depends(require_active)):
    """AI Writing Assistant: Generate personalized follow-up email from lead context"""
    lead = await db.leads.find_one({"lead_id": lead_id}, {"_id": 0})
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    
    activities = await db.activities.find({"related_lead_id": lead_id}, {"_id": 0}).sort("created_at", -1).to_list(10)
    
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        context = f"""
Lead: {lead.get('name')}
Company: {lead.get('company', 'Unknown')}
Email: {lead.get('email', 'N/A')}
Stage: {lead.get('stage', 'new')}
Value: ${lead.get('estimated_value', 0):,.2f}
Source: {lead.get('source', 'Unknown')}
Notes: {lead.get('notes', 'None')}
Last AI Summary: {lead.get('ai_summary', 'None')}

Recent Activities:
"""
        for a in activities[:5]:
            context += f"- {a.get('type')}: {a.get('title')} ({a.get('created_at', '')[:10]})\n"
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"draft_email_{lead_id}_{uuid.uuid4().hex[:6]}",
            system_message=f"""You are a professional sales email writer for {user.name}. Write a personalized follow-up email.
Return JSON: {{"subject": "string", "body": "string"}}
- Be professional but warm
- Reference specific details from their profile/notes
- If in negotiation stage, be more direct about closing
- If new lead, be introductory and value-focused
- Keep emails concise (under 150 words)
- Use sender name: {user.name}"""
        ).with_model("openai", "gpt-4o")
        
        response = await chat.send_message(UserMessage(text=context))
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            return {"subject": result.get("subject", "Follow up"), "body": result.get("body", response), "lead_name": lead.get("name")}
        return {"subject": "Follow up", "body": response, "lead_name": lead.get("name")}
    except Exception as e:
        logging.error(f"AI draft email error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

@api_router.get("/ai/next-best-action/{lead_id}")
async def ai_next_best_action(lead_id: str, user: User = Depends(require_active)):
    """Next-Best-Action: AI suggestion based on lead stage and activity history"""
    lead = await db.leads.find_one({"lead_id": lead_id}, {"_id": 0})
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    
    activities = await db.activities.find({"related_lead_id": lead_id}, {"_id": 0}).sort("created_at", -1).to_list(20)
    
    # Calculate days in current stage
    last_stage_change = None
    for a in activities:
        if a.get("type") == ActivityType.STAGE_CHANGE:
            last_stage_change = a.get("created_at")
            break
    
    days_in_stage = 0
    if last_stage_change:
        try:
            changed = datetime.fromisoformat(last_stage_change.replace('Z', '+00:00'))
            days_in_stage = (datetime.now(timezone.utc) - changed).days
        except Exception:
            pass
    elif lead.get("created_at"):
        try:
            created = lead["created_at"] if isinstance(lead["created_at"], str) else lead["created_at"].isoformat()
            created_dt = datetime.fromisoformat(created.replace('Z', '+00:00'))
            days_in_stage = (datetime.now(timezone.utc) - created_dt).days
        except Exception:
            pass
    
    # Days since last activity
    days_since_activity = 999
    if activities:
        try:
            last_act_time = activities[0].get("created_at", "")
            last_act_dt = datetime.fromisoformat(last_act_time.replace('Z', '+00:00'))
            days_since_activity = (datetime.now(timezone.utc) - last_act_dt).days
        except Exception:
            pass
    
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        context = f"""
Lead: {lead.get('name')}
Company: {lead.get('company', 'Unknown')}
Stage: {lead.get('stage')}
Days in current stage: {days_in_stage}
Days since last activity: {days_since_activity}
Value: ${lead.get('estimated_value', 0):,.2f}
AI Score: {lead.get('ai_score', 'N/A')}
Churn Risk: {lead.get('churn_risk', 'N/A')}
Notes: {lead.get('notes', 'None')}
Total activities: {len(activities)}

Recent activities:
"""
        for a in activities[:5]:
            context += f"- {a.get('type')}: {a.get('title')}\n"
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"nba_{lead_id}_{uuid.uuid4().hex[:6]}",
            system_message="""You are a sales strategy AI. Analyze the lead and suggest the SINGLE best next action.
Return JSON: {
    "action": "short action title",
    "reason": "brief explanation why",
    "urgency": "high/medium/low",
    "template": "optional email/message template if relevant"
}
Consider:
- If no activity for 3+ days: suggest follow-up
- If in negotiation 3+ days: suggest discount/closing strategy
- If new lead: suggest qualification call
- If high churn risk: suggest retention action
- Be specific and actionable"""
        ).with_model("openai", "gpt-4o")
        
        response = await chat.send_message(UserMessage(text=context))
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            return {
                "action": result.get("action", "Follow up"),
                "reason": result.get("reason", ""),
                "urgency": result.get("urgency", "medium"),
                "template": result.get("template"),
                "days_in_stage": days_in_stage,
                "days_since_activity": days_since_activity,
            }
        return {"action": "Follow up with lead", "reason": response[:200], "urgency": "medium", "days_in_stage": days_in_stage, "days_since_activity": days_since_activity}
    except Exception as e:
        logging.error(f"Next-best-action error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

# ============== APPOINTMENT ROUTES ==============

@api_router.get("/appointments")
async def get_appointments(user: User = Depends(get_current_user)):
    appointments = await db.appointments.find(
        {"owner_id": user.user_id}, {"_id": 0}
    ).sort("start_time", 1).to_list(500)
    return appointments

@api_router.post("/appointments")
async def create_appointment(appt: AppointmentCreate, user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "appointment_id": f"appt_{uuid.uuid4().hex[:12]}",
        "title": appt.title,
        "description": appt.description,
        "start_time": appt.start_time,
        "end_time": appt.end_time,
        "attendees": appt.attendees,
        "location": appt.location,
        "related_lead_id": appt.related_lead_id,
        "related_contact_id": appt.related_contact_id,
        "related_deal_id": appt.related_deal_id,
        "status": appt.status,
        "owner_id": user.user_id,
        "created_at": now,
        "updated_at": now,
    }
    await db.appointments.insert_one(doc)
    doc.pop("_id", None)
    await log_activity(user.user_id, ActivityType.MEETING, f"Scheduled: {appt.title}", appt.description)
    return doc

@api_router.get("/appointments/{appointment_id}")
async def get_appointment(appointment_id: str, user: User = Depends(get_current_user)):
    appt = await db.appointments.find_one(
        {"appointment_id": appointment_id, "owner_id": user.user_id}, {"_id": 0}
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return appt

@api_router.put("/appointments/{appointment_id}")
async def update_appointment(appointment_id: str, update: AppointmentUpdate, user: User = Depends(get_current_user)):
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.appointments.update_one(
        {"appointment_id": appointment_id, "owner_id": user.user_id},
        {"$set": update_data}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt = await db.appointments.find_one({"appointment_id": appointment_id}, {"_id": 0})
    return appt

@api_router.delete("/appointments/{appointment_id}")
async def delete_appointment(appointment_id: str, user: User = Depends(get_current_user)):
    result = await db.appointments.delete_one(
        {"appointment_id": appointment_id, "owner_id": user.user_id}
    )
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return {"message": "Appointment deleted"}

@api_router.post("/ai/appointment-chat")
async def ai_appointment_chat(msg: AIChatMessage, user: User = Depends(get_current_user)):
    """AI Appointment Setter - chat with AI to schedule meetings"""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage

        api_key = os.environ.get("EMERGENT_LLM_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")

        # Fetch existing appointments for context
        appointments = await db.appointments.find(
            {"owner_id": user.user_id}, {"_id": 0}
        ).sort("start_time", 1).to_list(50)

        # Fetch contacts and leads for linking
        contacts = await db.contacts.find(
            {"owner_id": user.user_id}, {"_id": 0, "name": 1, "email": 1, "contact_id": 1, "company": 1}
        ).to_list(200)
        leads = await db.leads.find(
            {"owner_id": user.user_id}, {"_id": 0, "name": 1, "email": 1, "lead_id": 1, "company": 1}
        ).to_list(200)

        contacts_summary = json.dumps([{"name": c.get("name"), "email": c.get("email"), "id": c.get("contact_id"), "company": c.get("company")} for c in contacts[:30]])
        leads_summary = json.dumps([{"name": l.get("name"), "email": l.get("email"), "id": l.get("lead_id"), "company": l.get("company")} for l in leads[:30]])

        upcoming = [a for a in appointments if a.get("start_time", "") >= datetime.now(timezone.utc).isoformat()]
        existing_appts = json.dumps([{"title": a.get("title"), "start": a.get("start_time"), "end": a.get("end_time"), "id": a.get("appointment_id")} for a in upcoming[:20]])

        session_id = msg.session_id or f"appt_chat_{user.user_id}_{uuid.uuid4().hex[:6]}"

        chat = LlmChat(
            api_key=api_key,
            session_id=session_id,
            system_message=f"""You are an AI Appointment Setter for a CRM system. Help the user schedule, reschedule, and manage meetings.

Current date/time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}
User: {user.name} ({user.email})

EXISTING UPCOMING APPOINTMENTS:
{existing_appts}

CRM CONTACTS (available to invite):
{contacts_summary}

CRM LEADS (available to invite):
{leads_summary}

INSTRUCTIONS:
- When the user wants to schedule a meeting, extract: title, date, start time, end time, attendees, location
- Use ISO 8601 format for times (YYYY-MM-DDTHH:MM:SS)
- Default meeting duration is 30 minutes if not specified
- Check for conflicts with existing appointments
- When you have enough info to create an appointment, respond with a JSON block wrapped in ```json ... ``` containing:
  {{
    "action": "create_appointment",
    "title": "string",
    "description": "string or null",
    "start_time": "ISO datetime",
    "end_time": "ISO datetime",
    "attendees": ["email or name"],
    "location": "string or null",
    "related_contact_id": "id or null",
    "related_lead_id": "id or null"
  }}
- For rescheduling, use: {{"action": "update_appointment", "appointment_id": "id", ...fields to update}}
- For cancellation: {{"action": "cancel_appointment", "appointment_id": "id"}}
- For listing: {{"action": "list_appointments"}}
- Always confirm details before creating. Be friendly and professional.
- If the user message is ambiguous, ask clarifying questions.
- Always provide a natural language response along with any JSON action block."""
        ).with_model("openai", "gpt-4o")

        response = await chat.send_message(UserMessage(text=msg.message))

        # Parse any action from the response
        action_result = None
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
        if json_match:
            try:
                action_data = json.loads(json_match.group(1))
                action = action_data.get("action")

                if action == "create_appointment":
                    now = datetime.now(timezone.utc).isoformat()
                    appt_doc = {
                        "appointment_id": f"appt_{uuid.uuid4().hex[:12]}",
                        "title": action_data.get("title", "Meeting"),
                        "description": action_data.get("description"),
                        "start_time": action_data.get("start_time"),
                        "end_time": action_data.get("end_time"),
                        "attendees": action_data.get("attendees", []),
                        "location": action_data.get("location"),
                        "related_lead_id": action_data.get("related_lead_id"),
                        "related_contact_id": action_data.get("related_contact_id"),
                        "related_deal_id": None,
                        "status": "scheduled",
                        "owner_id": user.user_id,
                        "created_at": now,
                        "updated_at": now,
                    }
                    await db.appointments.insert_one(appt_doc)
                    appt_doc.pop("_id", None)
                    await log_activity(user.user_id, ActivityType.MEETING, f"AI Scheduled: {appt_doc['title']}")
                    action_result = {"type": "created", "appointment": appt_doc}

                elif action == "update_appointment":
                    appt_id = action_data.get("appointment_id")
                    if appt_id:
                        update_fields = {k: v for k, v in action_data.items() if k not in ("action", "appointment_id") and v is not None}
                        update_fields["updated_at"] = datetime.now(timezone.utc).isoformat()
                        await db.appointments.update_one(
                            {"appointment_id": appt_id, "owner_id": user.user_id},
                            {"$set": update_fields}
                        )
                        updated = await db.appointments.find_one({"appointment_id": appt_id}, {"_id": 0})
                        action_result = {"type": "updated", "appointment": updated}

                elif action == "cancel_appointment":
                    appt_id = action_data.get("appointment_id")
                    if appt_id:
                        await db.appointments.update_one(
                            {"appointment_id": appt_id, "owner_id": user.user_id},
                            {"$set": {"status": "cancelled", "updated_at": datetime.now(timezone.utc).isoformat()}}
                        )
                        action_result = {"type": "cancelled", "appointment_id": appt_id}

                elif action == "list_appointments":
                    action_result = {"type": "list", "appointments": upcoming[:10]}

            except json.JSONDecodeError:
                pass

        # Clean the response text (remove JSON block for display)
        clean_response = re.sub(r'```json\s*\{.*?\}\s*```', '', response, flags=re.DOTALL).strip()

        return {
            "response": clean_response,
            "action_result": action_result,
            "session_id": session_id,
        }

    except Exception as e:
        logging.error(f"AI appointment chat error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

# ============== BREVO EMAIL HELPER ==============

def get_brevo_api():
    """Get configured Brevo API instance"""
    brevo_key = os.environ.get("BREVO_API_KEY")
    if not brevo_key:
        return None
    
    configuration = sib_api_v3_sdk.Configuration()
    configuration.api_key['api-key'] = brevo_key
    return sib_api_v3_sdk.TransactionalEmailsApi(sib_api_v3_sdk.ApiClient(configuration))

async def send_brevo_email(to_email: str, to_name: str, subject: str, html_content: str):
    """Send email via Brevo (Sendinblue) API"""
    api_instance = get_brevo_api()
    if not api_instance:
        logging.error("Brevo API not configured")
        return None
    
    try:
        send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
            to=[{"email": to_email, "name": to_name}],
            sender={"name": "GlobalOutsource Hub", "email": "globaloutsourcehub38@gmail.com"},
            subject=subject,
            html_content=html_content
        )
        
        response = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: api_instance.send_transac_email(send_smtp_email)
        )
        
        logging.info(f"Brevo email sent successfully to {to_email}, message_id: {response.message_id}")
        return response
        
    except ApiException as e:
        logging.error(f"Brevo API error: {e}")
        return None
    except Exception as e:
        logging.error(f"Email send error: {e}")
        return None

async def send_lead_welcome_email(lead: dict):
    """Send welcome email when a new lead is added"""
    if not lead.get("email"):
        return
    
    name = lead.get("name", "Valued Customer")
    email = lead.get("email")
    company = lead.get("company", "your company")
    
    subject = f"Welcome to GlobalOutsource Hub, {name}!"
    html_content = f"""
    <html>
    <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #3b82f6, #1d4ed8); padding: 30px; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">GlobalOutsource Hub</h1>
            </div>
            <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px;">
                <h2 style="color: #1f2937;">Hello {name}!</h2>
                <p>Thank you for your interest in GlobalOutsource Hub. We're excited to connect with you{f' and {company}' if company != 'your company' else ''}!</p>
                <p>Our team will be reaching out to you shortly to discuss how we can help you achieve your business goals.</p>
                <p>In the meantime, feel free to explore our services and reach out if you have any questions.</p>
                <div style="margin-top: 30px; padding: 20px; background: white; border-radius: 8px; border-left: 4px solid #3b82f6;">
                    <p style="margin: 0; font-weight: bold;">What's Next?</p>
                    <ul style="margin: 10px 0;">
                        <li>A dedicated team member will contact you within 24 hours</li>
                        <li>We'll schedule a discovery call to understand your needs</li>
                        <li>You'll receive a customized proposal tailored to your requirements</li>
                    </ul>
                </div>
                <p style="margin-top: 30px;">Best regards,<br><strong>The GlobalOutsource Hub Team</strong></p>
            </div>
            <div style="text-align: center; padding: 20px; color: #6b7280; font-size: 12px;">
                <p>GlobalOutsource Hub | info@globaloutsourcehub.com</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    await send_brevo_email(email, name, subject, html_content)

async def send_contact_update_email(contact: dict, updates: dict):
    """Send notification email when contact is updated"""
    if not contact.get("email"):
        return
    
    name = contact.get("name", "Valued Customer")
    email = contact.get("email")
    
    subject = "Your Profile Has Been Updated - GlobalOutsource Hub"
    html_content = f"""
    <html>
    <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #3b82f6, #1d4ed8); padding: 30px; border-radius: 10px 10px 0 0;">
                <h1 style="color: white; margin: 0;">GlobalOutsource Hub</h1>
            </div>
            <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px;">
                <h2 style="color: #1f2937;">Hello {name}!</h2>
                <p>This is a confirmation that your contact information has been updated in our system.</p>
                <p>If you did not request this change or have any concerns, please contact us immediately.</p>
                <div style="margin-top: 30px; padding: 20px; background: white; border-radius: 8px; border-left: 4px solid #10b981;">
                    <p style="margin: 0; font-weight: bold; color: #10b981;">✓ Profile Updated Successfully</p>
                </div>
                <p style="margin-top: 30px;">Thank you for being a valued member of GlobalOutsource Hub.</p>
                <p>Best regards,<br><strong>The GlobalOutsource Hub Team</strong></p>
            </div>
            <div style="text-align: center; padding: 20px; color: #6b7280; font-size: 12px;">
                <p>GlobalOutsource Hub | info@globaloutsourcehub.com</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    await send_brevo_email(email, name, subject, html_content)

# ============== COMMUNICATION ROUTES ==============

@api_router.post("/email/send")
async def send_email(email_request: EmailSendRequest, background_tasks: BackgroundTasks, user: User = Depends(get_current_user)):
    """Send email via Brevo (Sendinblue) API"""
    brevo_key = os.environ.get("BREVO_API_KEY")
    
    if not brevo_key:
        raise HTTPException(status_code=500, detail="Email service not configured. Please provide BREVO_API_KEY in environment variables.")
    
    try:
        # Get recipient name from contact if available
        recipient_name = "Customer"
        if email_request.contact_id:
            contact = await db.contacts.find_one({"contact_id": email_request.contact_id}, {"_id": 0})
            if contact:
                recipient_name = contact.get("name", "Customer")
        elif email_request.lead_id:
            lead = await db.leads.find_one({"lead_id": email_request.lead_id}, {"_id": 0})
            if lead:
                recipient_name = lead.get("name", "Customer")
        
        response = await send_brevo_email(
            to_email=email_request.to_email,
            to_name=recipient_name,
            subject=email_request.subject,
            html_content=email_request.content
        )
        
        if response:
            await log_activity(
                user.user_id,
                ActivityType.EMAIL,
                f"Email sent: {email_request.subject}",
                f"To: {email_request.to_email}",
                contact_id=email_request.contact_id,
                lead_id=email_request.lead_id
            )
            
            if email_request.contact_id:
                await update_contact_last_interaction(email_request.contact_id)
            
            return {"message": "Email sent successfully via Brevo", "message_id": response.message_id}
        else:
            raise HTTPException(status_code=500, detail="Failed to send email via Brevo")
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Email send error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send email: {str(e)}")

@api_router.post("/sms/send")
async def send_sms(sms_request: SMSRequest, user: User = Depends(get_current_user)):
    """Send SMS via Twilio"""
    account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
    twilio_number = os.environ.get("TWILIO_PHONE_NUMBER")
    
    if not all([account_sid, auth_token, twilio_number]):
        raise HTTPException(status_code=500, detail="SMS service not configured. Please provide TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_PHONE_NUMBER.")
    
    try:
        from twilio.rest import Client
        
        client = Client(account_sid, auth_token)
        
        message = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: client.messages.create(
                from_=twilio_number,
                to=sms_request.to_phone,
                body=sms_request.message
            )
        )
        
        await log_activity(
            user.user_id,
            ActivityType.SMS,
            f"SMS sent to {sms_request.to_phone}",
            sms_request.message[:100],
            contact_id=sms_request.contact_id,
            lead_id=sms_request.lead_id
        )
        
        if sms_request.contact_id:
            await update_contact_last_interaction(sms_request.contact_id)
        
        return {"message": "SMS sent successfully", "sid": message.sid}
        
    except Exception as e:
        logging.error(f"SMS send error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send SMS: {str(e)}")

@api_router.post("/whatsapp/send")
async def send_whatsapp(wa_request: WhatsAppRequest, user: User = Depends(get_current_user)):
    """Send WhatsApp message via Twilio"""
    account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
    twilio_wa_number = os.environ.get("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")
    
    if not all([account_sid, auth_token]):
        raise HTTPException(status_code=500, detail="WhatsApp service not configured. Please provide TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN.")
    
    try:
        from twilio.rest import Client
        
        client = Client(account_sid, auth_token)
        
        to_number = wa_request.to_phone if wa_request.to_phone.startswith("whatsapp:") else f"whatsapp:{wa_request.to_phone}"
        
        message = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: client.messages.create(
                from_=twilio_wa_number,
                to=to_number,
                body=wa_request.message
            )
        )
        
        await log_activity(
            user.user_id,
            ActivityType.WHATSAPP,
            f"WhatsApp sent to {wa_request.to_phone}",
            wa_request.message[:100],
            contact_id=wa_request.contact_id,
            lead_id=wa_request.lead_id
        )
        
        if wa_request.contact_id:
            await update_contact_last_interaction(wa_request.contact_id)
        
        return {"message": "WhatsApp message sent successfully", "sid": message.sid}
        
    except Exception as e:
        logging.error(f"WhatsApp send error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send WhatsApp: {str(e)}")

# ============== LOYALTY ROUTES ==============

@api_router.post("/loyalty/add-points/{contact_id}")
async def add_points(contact_id: str, points: int, description: str, user: User = Depends(get_current_user)):
    result = await add_loyalty_points(contact_id, points, description)
    if not result:
        raise HTTPException(status_code=404, detail="Contact not found")
    return result

@api_router.get("/loyalty/history/{contact_id}")
async def get_loyalty_history(contact_id: str, user: User = Depends(get_current_user)):
    transactions = await db.loyalty_transactions.find(
        {"contact_id": contact_id}, {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    return transactions

@api_router.get("/loyalty/inactive-contacts")
async def get_inactive_contacts(days: int = 30, user: User = Depends(get_current_user)):
    """Get contacts who haven't been contacted in X days for reactivation campaigns"""
    cutoff_date = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    
    query = {
        "$or": [
            {"last_interaction": {"$lt": cutoff_date}},
            {"last_interaction": None}
        ]
    }
    
    if user.role == UserRole.REP:
        query["owner_id"] = user.user_id
    
    contacts = await db.contacts.find(query, {"_id": 0}).to_list(100)
    return contacts

# ============== PAYMENT ROUTES (STRIPE) ==============

@api_router.post("/payments/create-intent")
async def create_payment_intent(payment: PaymentCreate, user: User = Depends(get_current_user)):
    """Create a Stripe payment intent"""
    stripe_key = os.environ.get("STRIPE_SECRET_KEY")
    
    if not stripe_key:
        raise HTTPException(status_code=500, detail="Payment service not configured. Please provide STRIPE_SECRET_KEY.")
    
    try:
        import stripe
        stripe.api_key = stripe_key
        
        intent = stripe.PaymentIntent.create(
            amount=int(payment.amount * 100),
            currency=payment.currency,
            metadata={
                "contact_id": payment.contact_id,
                "user_id": user.user_id
            }
        )
        
        return {"client_secret": intent.client_secret, "payment_intent_id": intent.id}
        
    except Exception as e:
        logging.error(f"Stripe error: {e}")
        raise HTTPException(status_code=500, detail=f"Payment error: {str(e)}")

@api_router.post("/payments/webhook")
async def stripe_webhook(request: Request):
    """Handle Stripe webhooks"""
    stripe_key = os.environ.get("STRIPE_SECRET_KEY")
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET")
    
    if not stripe_key:
        raise HTTPException(status_code=500, detail="Payment service not configured")
    
    try:
        import stripe
        stripe.api_key = stripe_key
        
        payload = await request.body()
        sig_header = request.headers.get("stripe-signature")
        
        if webhook_secret and sig_header:
            event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
        else:
            event = json.loads(payload)
        
        if event["type"] == "payment_intent.succeeded":
            payment_intent = event["data"]["object"]
            contact_id = payment_intent.get("metadata", {}).get("contact_id")
            
            if contact_id:
                # Award loyalty points (1 point per dollar)
                amount = payment_intent["amount"] / 100
                await add_loyalty_points(contact_id, int(amount), f"Payment: ${amount:.2f}")
        
        return {"status": "success"}
        
    except Exception as e:
        logging.error(f"Webhook error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

# ============== EMAIL SEQUENCES ==============

@api_router.post("/sequences")
async def create_email_sequence(name: str, steps: List[Dict], trigger_type: str, user: User = Depends(get_current_user)):
    """Create an automated email sequence"""
    sequence_id = f"seq_{uuid.uuid4().hex[:12]}"
    
    sequence = {
        "sequence_id": sequence_id,
        "name": name,
        "steps": steps,
        "trigger_type": trigger_type,
        "is_active": True,
        "owner_id": user.user_id,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.email_sequences.insert_one(sequence)
    return sequence

@api_router.get("/sequences")
async def get_sequences(user: User = Depends(get_current_user)):
    sequences = await db.email_sequences.find({"owner_id": user.user_id}, {"_id": 0}).to_list(100)
    return sequences

# ============== WORKFLOW AUTOMATION ROUTES ==============

class WorkflowNodeConfig(BaseModel):
    node_id: str
    type: str  # trigger, action, condition
    action_type: str  # e.g., new_lead, send_email, check_value
    label: str
    config: Dict[str, Any] = {}
    position: Dict[str, float] = {"x": 0, "y": 0}

class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    nodes: List[Dict[str, Any]] = []
    connections: List[Dict[str, str]] = []
    is_active: bool = False

class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    nodes: Optional[List[Dict[str, Any]]] = None
    connections: Optional[List[Dict[str, str]]] = None
    is_active: Optional[bool] = None

WORKFLOW_TEMPLATES = [
    {
        "template_id": "welcome_lead",
        "name": "Welcome New Lead",
        "description": "Automatically send a welcome email when a new lead is created",
        "category": "lead_management",
        "nodes": [
            {"node_id": "t1", "type": "trigger", "action_type": "new_lead", "label": "New Lead Created", "config": {}, "position": {"x": 250, "y": 50}},
            {"node_id": "a1", "type": "action", "action_type": "send_email", "label": "Send Welcome Email", "config": {"subject": "Welcome! We'd love to help you", "template": "welcome"}, "position": {"x": 250, "y": 200}},
        ],
        "connections": [{"from": "t1", "to": "a1"}],
    },
    {
        "template_id": "sms_new_lead",
        "name": "SMS Alert on New Lead",
        "description": "Send an SMS notification when a new lead comes in",
        "category": "notifications",
        "nodes": [
            {"node_id": "t1", "type": "trigger", "action_type": "new_lead", "label": "New Lead Created", "config": {}, "position": {"x": 250, "y": 50}},
            {"node_id": "a1", "type": "action", "action_type": "send_sms", "label": "Send SMS Alert", "config": {"message": "New lead: {{lead_name}} from {{lead_source}}"}, "position": {"x": 250, "y": 200}},
        ],
        "connections": [{"from": "t1", "to": "a1"}],
    },
    {
        "template_id": "deal_won_followup",
        "name": "Deal Won Celebration",
        "description": "Create a follow-up task and send a congratulations email when a deal is won",
        "category": "deal_management",
        "nodes": [
            {"node_id": "t1", "type": "trigger", "action_type": "deal_stage_change", "label": "Deal Stage Changed", "config": {"to_stage": "closed_won"}, "position": {"x": 250, "y": 50}},
            {"node_id": "a1", "type": "action", "action_type": "send_email", "label": "Send Congrats Email", "config": {"subject": "Congratulations on closing the deal!"}, "position": {"x": 100, "y": 200}},
            {"node_id": "a2", "type": "action", "action_type": "create_task", "label": "Create Onboarding Task", "config": {"title": "Onboard new client", "priority": "high"}, "position": {"x": 400, "y": 200}},
        ],
        "connections": [{"from": "t1", "to": "a1"}, {"from": "t1", "to": "a2"}],
    },
    {
        "template_id": "proposal_followup",
        "name": "Proposal Follow-Up",
        "description": "Automatically create a follow-up task when a lead moves to proposal stage",
        "category": "lead_management",
        "nodes": [
            {"node_id": "t1", "type": "trigger", "action_type": "lead_stage_change", "label": "Lead Stage Changed", "config": {"to_stage": "proposal"}, "position": {"x": 250, "y": 50}},
            {"node_id": "c1", "type": "condition", "action_type": "check_value", "label": "Value > $5000?", "config": {"field": "estimated_value", "operator": "gt", "value": 5000}, "position": {"x": 250, "y": 180}},
            {"node_id": "a1", "type": "action", "action_type": "create_task", "label": "Schedule Call", "config": {"title": "Follow up on proposal", "priority": "high"}, "position": {"x": 250, "y": 320}},
        ],
        "connections": [{"from": "t1", "to": "c1"}, {"from": "c1", "to": "a1"}],
    },
    {
        "template_id": "inactive_reactivation",
        "name": "Inactive Contact Reactivation",
        "description": "Send a re-engagement email to contacts who have been inactive",
        "category": "engagement",
        "nodes": [
            {"node_id": "t1", "type": "trigger", "action_type": "contact_inactive", "label": "Contact Inactive 30 Days", "config": {"days": 30}, "position": {"x": 250, "y": 50}},
            {"node_id": "a1", "type": "action", "action_type": "send_email", "label": "Send Re-engagement Email", "config": {"subject": "We miss you! Let's reconnect", "template": "reactivation"}, "position": {"x": 250, "y": 200}},
            {"node_id": "a2", "type": "action", "action_type": "add_note", "label": "Log Reactivation Attempt", "config": {"note": "Automated reactivation email sent"}, "position": {"x": 250, "y": 350}},
        ],
        "connections": [{"from": "t1", "to": "a1"}, {"from": "a1", "to": "a2"}],
    },
]

@api_router.get("/workflows/templates")
async def get_workflow_templates(user: User = Depends(get_current_user)):
    return WORKFLOW_TEMPLATES

@api_router.post("/workflows")
async def create_workflow(workflow: WorkflowCreate, user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "workflow_id": f"wf_{uuid.uuid4().hex[:12]}",
        "name": workflow.name,
        "description": workflow.description,
        "nodes": workflow.nodes,
        "connections": workflow.connections,
        "is_active": workflow.is_active,
        "owner_id": user.user_id,
        "executions_count": 0,
        "last_executed_at": None,
        "created_at": now,
        "updated_at": now,
    }
    await db.workflows.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api_router.get("/workflows")
async def get_workflows(user: User = Depends(get_current_user)):
    workflows = await db.workflows.find({"owner_id": user.user_id}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return workflows

@api_router.get("/workflows/{workflow_id}")
async def get_workflow(workflow_id: str, user: User = Depends(get_current_user)):
    wf = await db.workflows.find_one({"workflow_id": workflow_id, "owner_id": user.user_id}, {"_id": 0})
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return wf

@api_router.put("/workflows/{workflow_id}")
async def update_workflow(workflow_id: str, update: WorkflowUpdate, user: User = Depends(get_current_user)):
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.workflows.update_one(
        {"workflow_id": workflow_id, "owner_id": user.user_id},
        {"$set": update_data}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Workflow not found")
    wf = await db.workflows.find_one({"workflow_id": workflow_id}, {"_id": 0})
    return wf

@api_router.delete("/workflows/{workflow_id}")
async def delete_workflow(workflow_id: str, user: User = Depends(get_current_user)):
    result = await db.workflows.delete_one({"workflow_id": workflow_id, "owner_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return {"message": "Workflow deleted"}

@api_router.post("/workflows/{workflow_id}/toggle")
async def toggle_workflow(workflow_id: str, user: User = Depends(get_current_user)):
    wf = await db.workflows.find_one({"workflow_id": workflow_id, "owner_id": user.user_id}, {"_id": 0})
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    new_state = not wf.get("is_active", False)
    await db.workflows.update_one(
        {"workflow_id": workflow_id},
        {"$set": {"is_active": new_state, "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    return {"is_active": new_state}

@api_router.post("/workflows/{workflow_id}/execute")
async def execute_workflow(workflow_id: str, user: User = Depends(get_current_user)):
    """Test execute a workflow"""
    wf = await db.workflows.find_one({"workflow_id": workflow_id, "owner_id": user.user_id}, {"_id": 0})
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    execution = {
        "execution_id": f"exec_{uuid.uuid4().hex[:12]}",
        "workflow_id": workflow_id,
        "status": "completed",
        "trigger_data": {"test": True},
        "steps_executed": len(wf.get("nodes", [])),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "user_id": user.user_id,
    }
    await db.workflow_executions.insert_one(execution)
    execution.pop("_id", None)
    
    await db.workflows.update_one(
        {"workflow_id": workflow_id},
        {"$set": {"last_executed_at": execution["started_at"]}, "$inc": {"executions_count": 1}}
    )
    return execution

@api_router.get("/workflows/{workflow_id}/executions")
async def get_workflow_executions(workflow_id: str, user: User = Depends(get_current_user)):
    executions = await db.workflow_executions.find(
        {"workflow_id": workflow_id, "user_id": user.user_id}, {"_id": 0}
    ).sort("started_at", -1).to_list(50)
    return executions

# ============== INVOICES & FINANCIAL TRACKING ROUTES ==============

class InvoiceItemCreate(BaseModel):
    description: str
    quantity: float = 1
    unit_price: float
    tax_rate: float = 0

class InvoiceCreate(BaseModel):
    contact_id: Optional[str] = None
    deal_id: Optional[str] = None
    items: List[InvoiceItemCreate]
    due_date: Optional[str] = None
    notes: Optional[str] = None
    currency: str = "USD"

class InvoiceUpdate(BaseModel):
    status: Optional[str] = None
    items: Optional[List[InvoiceItemCreate]] = None
    due_date: Optional[str] = None
    notes: Optional[str] = None

class QuoteCreate(BaseModel):
    contact_id: Optional[str] = None
    deal_id: Optional[str] = None
    items: List[InvoiceItemCreate]
    valid_until: Optional[str] = None
    notes: Optional[str] = None
    currency: str = "USD"

class ExpenseCreate(BaseModel):
    category: str
    amount: float
    description: Optional[str] = None
    date: Optional[str] = None
    vendor: Optional[str] = None
    receipt_url: Optional[str] = None

def calc_invoice_totals(items):
    subtotal = sum(i.get("quantity", 1) * i.get("unit_price", 0) for i in items)
    tax = sum(i.get("quantity", 1) * i.get("unit_price", 0) * i.get("tax_rate", 0) / 100 for i in items)
    return {"subtotal": round(subtotal, 2), "tax": round(tax, 2), "total": round(subtotal + tax, 2)}

@api_router.post("/invoices")
async def create_invoice(inv: InvoiceCreate, user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    items_dicts = [item.model_dump() for item in inv.items]
    totals = calc_invoice_totals(items_dicts)
    
    count = await db.invoices.count_documents({"owner_id": user.user_id})
    invoice_number = f"INV-{count + 1001:04d}"
    
    contact_name = None
    if inv.contact_id:
        contact = await db.contacts.find_one({"contact_id": inv.contact_id}, {"_id": 0, "name": 1})
        if contact:
            contact_name = contact["name"]
    
    doc = {
        "invoice_id": f"inv_{uuid.uuid4().hex[:12]}",
        "invoice_number": invoice_number,
        "contact_id": inv.contact_id,
        "contact_name": contact_name,
        "deal_id": inv.deal_id,
        "items": items_dicts,
        "subtotal": totals["subtotal"],
        "tax": totals["tax"],
        "total": totals["total"],
        "currency": inv.currency,
        "status": "draft",
        "due_date": inv.due_date,
        "notes": inv.notes,
        "owner_id": user.user_id,
        "created_at": now,
        "updated_at": now,
    }
    await db.invoices.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api_router.get("/invoices")
async def get_invoices(
    user: User = Depends(get_current_user),
    status: Optional[str] = None,
    contact_id: Optional[str] = None,
):
    query = {"owner_id": user.user_id}
    if status:
        query["status"] = status
    if contact_id:
        query["contact_id"] = contact_id
    invoices = await db.invoices.find(query, {"_id": 0}).sort("created_at", -1).to_list(200)
    return invoices

@api_router.get("/invoices/{invoice_id}")
async def get_invoice(invoice_id: str, user: User = Depends(get_current_user)):
    inv = await db.invoices.find_one({"invoice_id": invoice_id, "owner_id": user.user_id}, {"_id": 0})
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return inv

@api_router.put("/invoices/{invoice_id}")
async def update_invoice(invoice_id: str, update: InvoiceUpdate, user: User = Depends(get_current_user)):
    update_data = {}
    if update.status is not None:
        update_data["status"] = update.status
    if update.due_date is not None:
        update_data["due_date"] = update.due_date
    if update.notes is not None:
        update_data["notes"] = update.notes
    if update.items is not None:
        items_dicts = [item.model_dump() for item in update.items]
        totals = calc_invoice_totals(items_dicts)
        update_data["items"] = items_dicts
        update_data.update(totals)
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    result = await db.invoices.update_one(
        {"invoice_id": invoice_id, "owner_id": user.user_id},
        {"$set": update_data}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Invoice not found")
    inv = await db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    return inv

@api_router.delete("/invoices/{invoice_id}")
async def delete_invoice(invoice_id: str, user: User = Depends(get_current_user)):
    result = await db.invoices.delete_one({"invoice_id": invoice_id, "owner_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {"message": "Invoice deleted"}

@api_router.post("/quotes")
async def create_quote(q: QuoteCreate, user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    items_dicts = [item.model_dump() for item in q.items]
    totals = calc_invoice_totals(items_dicts)
    
    count = await db.quotes.count_documents({"owner_id": user.user_id})
    quote_number = f"QT-{count + 1001:04d}"
    
    contact_name = None
    if q.contact_id:
        contact = await db.contacts.find_one({"contact_id": q.contact_id}, {"_id": 0, "name": 1})
        if contact:
            contact_name = contact["name"]
    
    doc = {
        "quote_id": f"qt_{uuid.uuid4().hex[:12]}",
        "quote_number": quote_number,
        "contact_id": q.contact_id,
        "contact_name": contact_name,
        "deal_id": q.deal_id,
        "items": items_dicts,
        "subtotal": totals["subtotal"],
        "tax": totals["tax"],
        "total": totals["total"],
        "currency": q.currency,
        "status": "draft",
        "valid_until": q.valid_until,
        "notes": q.notes,
        "owner_id": user.user_id,
        "created_at": now,
        "updated_at": now,
    }
    await db.quotes.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api_router.get("/quotes")
async def get_quotes(
    user: User = Depends(get_current_user),
    status: Optional[str] = None,
):
    query = {"owner_id": user.user_id}
    if status:
        query["status"] = status
    quotes = await db.quotes.find(query, {"_id": 0}).sort("created_at", -1).to_list(200)
    return quotes

@api_router.put("/quotes/{quote_id}")
async def update_quote(quote_id: str, update: Dict[str, Any], user: User = Depends(get_current_user)):
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = await db.quotes.update_one(
        {"quote_id": quote_id, "owner_id": user.user_id},
        {"$set": update}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Quote not found")
    return await db.quotes.find_one({"quote_id": quote_id}, {"_id": 0})

@api_router.post("/quotes/{quote_id}/convert")
async def convert_quote_to_invoice(quote_id: str, user: User = Depends(get_current_user)):
    """Convert a quote to an invoice"""
    quote = await db.quotes.find_one({"quote_id": quote_id, "owner_id": user.user_id}, {"_id": 0})
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")
    
    now = datetime.now(timezone.utc).isoformat()
    count = await db.invoices.count_documents({"owner_id": user.user_id})
    invoice_number = f"INV-{count + 1001:04d}"
    
    doc = {
        "invoice_id": f"inv_{uuid.uuid4().hex[:12]}",
        "invoice_number": invoice_number,
        "contact_id": quote.get("contact_id"),
        "contact_name": quote.get("contact_name"),
        "deal_id": quote.get("deal_id"),
        "items": quote["items"],
        "subtotal": quote["subtotal"],
        "tax": quote["tax"],
        "total": quote["total"],
        "currency": quote.get("currency", "USD"),
        "status": "sent",
        "due_date": None,
        "notes": f"Converted from quote {quote.get('quote_number', quote_id)}",
        "owner_id": user.user_id,
        "created_at": now,
        "updated_at": now,
    }
    await db.invoices.insert_one(doc)
    doc.pop("_id", None)
    
    await db.quotes.update_one({"quote_id": quote_id}, {"$set": {"status": "converted", "updated_at": now}})
    return doc

@api_router.post("/expenses")
async def create_expense(exp: ExpenseCreate, user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "expense_id": f"exp_{uuid.uuid4().hex[:12]}",
        "category": exp.category,
        "amount": exp.amount,
        "description": exp.description,
        "date": exp.date or now[:10],
        "vendor": exp.vendor,
        "receipt_url": exp.receipt_url,
        "owner_id": user.user_id,
        "created_at": now,
    }
    await db.expenses.insert_one(doc)
    doc.pop("_id", None)
    return doc

@api_router.get("/expenses")
async def get_expenses(
    user: User = Depends(get_current_user),
    category: Optional[str] = None,
):
    query = {"owner_id": user.user_id}
    if category:
        query["category"] = category
    expenses = await db.expenses.find(query, {"_id": 0}).sort("created_at", -1).to_list(200)
    return expenses

@api_router.delete("/expenses/{expense_id}")
async def delete_expense(expense_id: str, user: User = Depends(get_current_user)):
    result = await db.expenses.delete_one({"expense_id": expense_id, "owner_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Expense not found")
    return {"message": "Expense deleted"}

@api_router.get("/financial/summary")
async def get_financial_summary(user: User = Depends(get_current_user)):
    """Get financial overview: revenue, expenses, outstanding"""
    invoices = await db.invoices.find({"owner_id": user.user_id}, {"_id": 0}).to_list(1000)
    expenses = await db.expenses.find({"owner_id": user.user_id}, {"_id": 0}).to_list(1000)
    
    total_invoiced = sum(i.get("total", 0) for i in invoices)
    paid_invoices = sum(i.get("total", 0) for i in invoices if i.get("status") == "paid")
    outstanding = sum(i.get("total", 0) for i in invoices if i.get("status") in ("sent", "overdue"))
    draft_value = sum(i.get("total", 0) for i in invoices if i.get("status") == "draft")
    total_expenses = sum(e.get("amount", 0) for e in expenses)
    net_income = paid_invoices - total_expenses
    
    # Expense breakdown by category
    expense_by_category = {}
    for e in expenses:
        cat = e.get("category", "other")
        expense_by_category[cat] = expense_by_category.get(cat, 0) + e.get("amount", 0)
    
    # Monthly revenue (last 6 months)
    monthly_revenue = {}
    for inv in invoices:
        if inv.get("status") == "paid" and inv.get("created_at"):
            month_key = inv["created_at"][:7]
            monthly_revenue[month_key] = monthly_revenue.get(month_key, 0) + inv.get("total", 0)
    
    return {
        "total_invoiced": round(total_invoiced, 2),
        "paid": round(paid_invoices, 2),
        "outstanding": round(outstanding, 2),
        "draft_value": round(draft_value, 2),
        "total_expenses": round(total_expenses, 2),
        "net_income": round(net_income, 2),
        "invoice_count": len(invoices),
        "expense_count": len(expenses),
        "expense_by_category": expense_by_category,
        "monthly_revenue": monthly_revenue,
    }

# ============== TEAM ROUTES ==============

@api_router.get("/team/members")
async def get_team_members(user: User = Depends(require_active)):
    if user.role in [UserRole.TRAINEE, UserRole.CLIENT]:
        return [user.model_dump()]
    
    users = await db.users.find({"status": UserStatus.ACTIVE}, {"_id": 0}).to_list(100)
    return users

# ============== ROOT ROUTES ==============

@api_router.get("/")
async def root():
    return {"message": "BizCRM Hub API", "version": "2.0.0"}

@api_router.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}

# Include routers
app.include_router(auth_router)
app.include_router(api_router)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
