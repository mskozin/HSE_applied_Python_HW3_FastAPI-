from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator


# ==================== User Schemas ====================


class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserLogin(BaseModel):
    username: str
    password: str


# ==================== Token Schemas ====================


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: Optional[str] = None


# ==================== Link Schemas ====================


class LinkCreate(BaseModel):
    original_url: HttpUrl
    custom_alias: Optional[str] = Field(None, min_length=3, max_length=50)
    expires_at: Optional[datetime] = None

    @field_validator("custom_alias")
    @classmethod
    def validate_custom_alias(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            # Разрешаем только буквы, цифры и дефис
            if not v.replace("-", "").isalnum():
                raise ValueError("custom_alias должен содержать только буквы, цифры и дефис")
        return v


class LinkUpdate(BaseModel):
    original_url: Optional[HttpUrl] = None
    custom_alias: Optional[str] = Field(None, min_length=3, max_length=50)
    expires_at: Optional[datetime] = None

    @field_validator("custom_alias")
    @classmethod
    def validate_custom_alias(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not v.replace("-", "").isalnum():
                raise ValueError("custom_alias должен содержать только буквы, цифры и дефис")
        return v


class LinkResponse(BaseModel):
    short_code: str
    original_url: str
    custom_alias: Optional[str] = None
    click_count: int
    created_at: datetime
    last_accessed_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    is_anonymous: bool
    full_short_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class LinkStats(LinkResponse):
    pass


class LinkSearchResponse(BaseModel):
    short_code: str
    original_url: str
    custom_alias: Optional[str] = None
    created_at: datetime
    click_count: int

    model_config = ConfigDict(from_attributes=True)


# ==================== Analytics Schemas ====================


class ExpiredLinkInfo(BaseModel):
    short_code: str
    original_url: str
    custom_alias: Optional[str] = None
    created_at: datetime
    expired_at: datetime
    total_clicks: int

    model_config = ConfigDict(from_attributes=True)


class ExpiredLinksList(BaseModel):
    links: list[ExpiredLinkInfo]
    total: int
