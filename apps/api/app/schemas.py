from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class BuyerCreate(BaseModel):
    business_name: str = Field(min_length=2, max_length=200)
    contact_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=12, max_length=128)

class BuyerResponse(BaseModel):
    id: str
    business_name: str
    contact_name: str
    email: EmailStr
    phone: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
