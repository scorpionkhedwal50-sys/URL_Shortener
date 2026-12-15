from pydantic import BaseModel, HttpUrl, ConfigDict, EmailStr, Field
from typing import Optional

from datetime import datetime

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    
class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class URLCreate(BaseModel):
    original_url: HttpUrl
    custom_alias: Optional[str] = None
    
class URLResponse(BaseModel):
    original_url: str
    short_url: str
    short_code: str
    is_custom: bool
    
class URLStats(BaseModel):
    original_url:str
    short_code:str
    clicks: int
    is_custom: bool
    
    model_config = ConfigDict(from_attributes=True)
    