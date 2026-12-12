from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import get_db, require_role
from app.core.errors import AppException
from app.core.config import settings
from app.models.category import Category
from app.models.menu_item import MenuItem
from app.schemas.admin import (CategoryIn, CategoryPatch, CategoryAdminOut,
                                MenuItemIn, MenuItemPatch, MenuItemAdminOut,
                                AvailabilityIn, ImageUploadOut)
from app.services.image_service import save_image, ALLOWED
from app.utils.money import money, money_str

router = APIRouter(prefix="/api/v1/admin", tags=["admin-menu"],
                   dependencies=[Depends(require_role("admin"))])

# Categories
@router.get("/categories", response_model=list[CategoryAdminOut])
async def list_categories(db: AsyncSession = Depends(get_db)):
    r = await db.execute(select(Category).order_by(Category.sort_order, Category.name))
    return [CategoryAdminOut(id=c.id, name=c.name, sort_order=c.sort_order, is_active=c.is_active)
            for c in r.scalars().all()]

@router.post("/categories", response_model=CategoryAdminOut, status_code=201)
async def create_category(body: CategoryIn, db: AsyncSession = Depends(get_db)):
    c = Category(name=body.name, sort_order=body.sort_order, is_active=body.is_active)
    db.add(c); await db.commit(); await db.refresh(c)
    return CategoryAdminOut(id=c.id, name=c.name, sort_order=c.sort_order, is_active=c.is_active)

@router.patch("/categories/{cid}", response_model=CategoryAdminOut)
async def patch_category(cid: int, body: CategoryPatch, db: AsyncSession = Depends(get_db)):
    c = await db.get(Category, cid)
    if not c: raise AppException(404, "NOT_FOUND", "Not found")
    for k, v in body.model_dump(exclude_unset=True).items(): setattr(c, k, v)
    await db.commit(); await db.refresh(c)
    return CategoryAdminOut(id=c.id, name=c.name, sort_order=c.sort_order, is_active=c.is_active)

@router.delete("/categories/{cid}", status_code=204)
async def delete_category(cid: int, db: AsyncSession = Depends(get_db)):
    c = await db.get(Category, cid)
    if not c: raise AppException(404, "NOT_FOUND", "Not found")
    from sqlalchemy import func
    n = (await db.execute(select(func.count()).select_from(MenuItem).where(MenuItem.category_id == cid))).scalar() or 0
    if n: raise AppException(409, "CATEGORY_NOT_EMPTY", "Category has items", {"item_count": n})
    await db.delete(c); await db.commit()

# Items
def _item_out(m: MenuItem) -> MenuItemAdminOut:
    return MenuItemAdminOut(id=m.id, category_id=m.category_id, name=m.name, description=m.description,
                            price=money_str(m.price), image_url=m.image_url, is_available=m.is_available,
                            is_active=m.is_active, sort_order=m.sort_order)

@router.get("/items", response_model=list[MenuItemAdminOut])
async def list_items(category_id: int | None = None, is_active: bool | None = None,
                     is_available: bool | None = None, db: AsyncSession = Depends(get_db)):
    q = select(MenuItem)
    if category_id is not None: q = q.where(MenuItem.category_id == category_id)
    if is_active is not None: q = q.where(MenuItem.is_active == is_active)
    if is_available is not None: q = q.where(MenuItem.is_available == is_available)
    r = await db.execute(q.order_by(MenuItem.sort_order, MenuItem.name))
    return [_item_out(m) for m in r.scalars().all()]

@router.post("/items", response_model=MenuItemAdminOut, status_code=201)
async def create_item(body: MenuItemIn, db: AsyncSession = Depends(get_db)):
    if not await db.get(Category, body.category_id):
        raise AppException(422, "VALIDATION_ERROR", "Category not found",
                           {"fields": [{"field": "category_id", "message": "invalid"}]})
    m = MenuItem(category_id=body.category_id, name=body.name, description=body.description,
                 price=money(body.price), image_url=body.image_url,
                 is_available=body.is_available, is_active=body.is_active, sort_order=body.sort_order)
    db.add(m); await db.commit(); await db.refresh(m)
    return _item_out(m)

@router.patch("/items/{iid}", response_model=MenuItemAdminOut)
async def patch_item(iid: int, body: MenuItemPatch, db: AsyncSession = Depends(get_db)):
    m = await db.get(MenuItem, iid)
    if not m: raise AppException(404, "NOT_FOUND", "Not found")
    data = body.model_dump(exclude_unset=True)
    if "price" in data: m.price = money(data.pop("price"))
    for k, v in data.items(): setattr(m, k, v)
    await db.commit(); await db.refresh(m)
    return _item_out(m)

@router.patch("/items/{iid}/availability", response_model=MenuItemAdminOut)
async def toggle_availability(iid: int, body: AvailabilityIn, db: AsyncSession = Depends(get_db)):
    m = await db.get(MenuItem, iid)
    if not m: raise AppException(404, "NOT_FOUND", "Not found")
    m.is_available = body.is_available
    await db.commit(); await db.refresh(m)
    return _item_out(m)

@router.delete("/items/{iid}", status_code=204)
async def delete_item(iid: int, db: AsyncSession = Depends(get_db)):
    m = await db.get(MenuItem, iid)
    if not m: raise AppException(404, "NOT_FOUND", "Not found")
    await db.delete(m); await db.commit()

@router.post("/uploads/image", response_model=ImageUploadOut)
async def upload_image(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED:
        raise AppException(422, "VALIDATION_ERROR", "Invalid file type",
                           {"fields": [{"field": "file", "message": "jpeg/png/webp only"}]})
    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise AppException(422, "VALIDATION_ERROR", "File too large",
                           {"fields": [{"field": "file", "message": f"max {settings.MAX_UPLOAD_MB} MB"}]})
    url = save_image(data, file.content_type)
    return ImageUploadOut(image_url=url)