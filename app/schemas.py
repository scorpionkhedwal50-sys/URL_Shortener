from pydantic import BaseModel, HttpUrl, ConfigDict, EmailStr, Field, field_validator
from typing import Optional
from datetime import datetime, timezone, date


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
    expires_at: Optional[datetime] = None
    
    @field_validator("expires_at")
    @classmethod
    def validate_expiration(cls, value):
        if value is not None:
            if value.tzinfo is None:
                raise ValueError("Expiration date must include a timezone.")
            
            value = value.astimezone(timezone.utc)
            
            if value <= datetime.now(timezone.utc):
                raise ValueError("Expiration date must be the future")
        return value
    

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
    
class AliasUpdate(BaseModel):
    custom_alias: str = Field(min_length=3, max_length=50)
    
class DailyURLTrend(BaseModel):
    date: date
    count: int
    
class URLTrendsResponse(BaseModel):
    start_date: date
    end_date: date
    total_urls_created: int
    daily_trends: list[DailyURLTrend]

class InactiveUser(BaseModel):
    user_id: int
    email: str
    last_url_created_at: datetime | None
    total_urls: int


class InactiveUsersResponse(BaseModel):
    inactive_period_days: int
    total_inactive_users: int
    inactive_users: list[InactiveUser]
    
class RefreshTokenRequest(BaseModel):
    refresh_token: str
    

class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
