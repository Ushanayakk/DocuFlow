from datetime import date
from pydantic import BaseModel, EmailStr, Field, ConfigDict

class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    account_status: str
    model_config = ConfigDict(from_attributes=True)

class ProjectIn(BaseModel):
    project_name: str = Field(min_length=2, max_length=200)
    project_code: str = Field(min_length=2, max_length=80)
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None

class MemberIn(BaseModel):
    user_id: int
    can_upload: bool = False

class PermissionIn(BaseModel):
    user_id: int
    permission_type: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    full_name: str
