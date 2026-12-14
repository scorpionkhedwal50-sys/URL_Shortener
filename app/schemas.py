from pydantic import BaseModel, HttpUrl, ConfigDict
from typing import Optional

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
    