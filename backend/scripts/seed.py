import asyncio
from decimal import Decimal
from sqlalchemy import select
from app.db.session import init_db, SessionLocal
from app.core.security import hash_password
from app.models.staff_user import StaffUser
from app.models.restaurant_settings import RestaurantSettings
from app.models.category import Category
from app.models.menu_item import MenuItem
from app.models.table import Table

async def main():
    await init_db()
    async with SessionLocal() as db:
        if (await db.execute(select(StaffUser).where(StaffUser.username == "admin"))).scalar_one_or_none():
            print("Seed already present; skipping."); return

        db.add(RestaurantSettings(id=1, restaurant_name="Night Bite",
                                  tax_percent=Decimal("16.00"), service_charge_percent=Decimal("0.00")))
        db.add_all([
            StaffUser(username="admin",   password_hash=hash_password("admin12345"),   role="admin"),
            StaffUser(username="kitchen", password_hash=hash_password("kitchen12345"), role="kitchen"),
        ])

        cats = {}
        for i, name in enumerate(["Burgers","Wraps","Pizza","Pasta","Loaded Fries","Cool Things"], start=1):
            c = Category(name=name, sort_order=i)
            db.add(c); await db.flush(); cats[name] = c

        items = [
            ("Classic Zinger", "Crispy chicken fillet burger", Decimal("590.00"), "Burgers"),
            ("Double Decker Smash", "Double patty smash burger", Decimal("890.00"), "Burgers"),
            ("Pepperoni Overload", "Loaded pepperoni pizza", Decimal("990.00"), "Pizza"),
            ("Animal Style Loaded Fries", "Fries with cheese and sauce", Decimal("490.00"), "Loaded Fries"),
        ]
        for name, desc, price, cat in items:
            db.add(MenuItem(category_id=cats[cat].id, name=name, description=desc, price=price))

        for n in (1, 2, 3):
            db.add(Table(table_no=n))

        await db.commit()
        print("Seed OK — Night Bite")
        print("Logins: admin/admin12345 | kitchen/kitchen12345")
        print("Tables 1-3. Download QR: GET /api/v1/admin/tables/{n}/qr.png")

if __name__ == "__main__":
    asyncio.run(main())