from enum import Enum
from typing import Optional
from pydantic import BaseModel,ConfigDict, EmailStr,Field

class Vendor(str, Enum):
    CONSULTANT = "Consultant"
    UPCOMING_PROJECT = "Upcoming Project"
    PROSPECTS = "Prospects"
    EXISTING_CLIENT = "Existing Client"
    REFERENCES = "References"
    INDIAMART = "Indiamart"

class Lead(BaseModel):
    name: str
    company_name: str
    city: str
    state: str 
    # contact_number: Optional[str] = Field(
    #     default=None,
    #     pattern=r"^[6-9]\d{9}$",      # Indian 10-digit mobile
    #     description="Must be a valid 10-digit Indian phone number"
    # )
    contact_number: Optional[str] = None
    enquiry_type:str|None = None
    email: str = None
    requirement: str |None = None
    vendor: Vendor | None = None

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

class LeadStatus(str, Enum):
    open = "open"
    inprogress = "inprogress"
    closed = "closed"
class LeadStage(str, Enum):
    cold = "cold"
    warm = "warm"
    hot = "hot"
    poraise = "poraised"

class EditLead(BaseModel):
    id: list[int] = Field(default_factory=list)
    name: str |None =None
    contact_number: Optional[str] = Field(
        default=None,
        pattern=r"^[6-9]\d{9}$",      # Indian 10-digit mobile
        description="Must be a valid 10-digit Indian phone number"
    )
    email: Optional[str] = None
    requirement: Optional[str] = None
    status: Optional[LeadStatus] = None
    stage: Optional[LeadStage] = None
    next_followup:str | None =None
    enquiry_type:Optional[str] = None
    vendor: Optional[Vendor] = None
    status: Optional[str] = None
    assigned_to: Optional[int] = None

    model_config = { "use_enum_values": True}

class SearchLead(BaseModel):
    id:int |None = None
    city: str |None = None
    state: str |None = None
    enquiry_type:str |None = None
    vendor: Vendor | None = None
    status: Optional[str] = None
    assigned_to: Optional[int] = None
    last_id:int |None = None
    limit: int = 10

    model_config = ConfigDict(extra="forbid", use_enum_values=True)
