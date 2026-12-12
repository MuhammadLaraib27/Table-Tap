from pydantic import BaseModel, Field

class SessionRequest(BaseModel):
    table_no: int = Field(gt=0, le=9999)
    sig: str = Field(min_length=64, max_length=64)
    session_id: str | None = None

class SessionResponse(BaseModel):
    access_token: str
    session_id: str
    table_no: int
    expires_in: int

class StaffLoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=60)
    password: str = Field(min_length=8, max_length=128)

class StaffTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str

class StaffMeResponse(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool