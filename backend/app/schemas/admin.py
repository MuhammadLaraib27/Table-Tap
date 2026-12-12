from pydantic import BaseModel, Field

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    sort_order: int = 0
    is_active: bool = True

class CategoryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    sort_order: int | None = None
    is_active: bool | None = None

class CategoryAdminOut(BaseModel):
    id: int
    name: str
    sort_order: int
    is_active: bool

class MenuItemIn(BaseModel):
    category_id: int
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    price: float = Field(gt=0)
    image_url: str | None = None
    is_available: bool = True
    is_active: bool = True
    sort_order: int = 0

class MenuItemPatch(BaseModel):
    category_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    price: float | None = Field(default=None, gt=0)
    image_url: str | None = None
    is_available: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = None

class MenuItemAdminOut(BaseModel):
    id: int
    category_id: int
    name: str
    description: str | None
    price: str
    image_url: str | None
    is_available: bool
    is_active: bool
    sort_order: int

class AvailabilityIn(BaseModel):
    is_available: bool

class TableIn(BaseModel):
    table_no: int = Field(gt=0, le=9999)

class TableAdminOut(BaseModel):
    id: int
    table_no: int
    is_active: bool

class TableActivePatch(BaseModel):
    is_active: bool

class StaffIn(BaseModel):
    username: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(pattern=r"^(admin|kitchen)$")

class StaffPatch(BaseModel):
    role: str | None = Field(default=None, pattern=r"^(admin|kitchen)$")
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool | None = None

class StaffAdminOut(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool

class ImageUploadOut(BaseModel):
    image_url: str