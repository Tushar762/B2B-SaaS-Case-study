from app import app, db
from models import Company, Warehouse, ProductType, Product, Inventory, Supplier, SalesActivity, product_suppliers
from datetime import datetime, timedelta
from decimal import Decimal

def seed():
    with app.app_context():
        # Clean up
        db.drop_all()
        db.create_all()

        # 1. Create Company
        company = Company(name="Bynry Utilities")
        db.session.add(company)
        db.session.flush()

        # 2. Create Warehouses
        w1 = Warehouse(company_id=company.id, name="Main Warehouse", location="Pune")
        w2 = Warehouse(company_id=company.id, name="Sub Warehouse", location="Mumbai")
        db.session.add_all([w1, w2])
        db.session.flush()

        # 3. Create Product Types
        pt1 = ProductType(name="Electronics", default_threshold=20)
        pt2 = ProductType(name="Furniture", default_threshold=5)
        db.session.add_all([pt1, pt2])
        db.session.flush()

        # 4. Create Supplier
        supplier = Supplier(name="Tech Supply Corp", contact_email="orders@techsupply.com")
        db.session.add(supplier)
        db.session.flush()

        # 5. Create Product
        p1 = Product(name="Widget A", sku="WID-001", price=Decimal("49.99"), type_id=pt1.id, company_id=company.id)
        p1.suppliers.append(supplier)
        db.session.add(p1)
        db.session.flush()

        # 6. Create Inventory (Low stock: 5 <= 20)
        inv = Inventory(product_id=p1.id, warehouse_id=w1.id, quantity=5)
        db.session.add(inv)

        # 7. Add Recent Sales Activity (needed for alert logic)
        # 60 units sold in 30 days = 2 per day. 5 stock / 2 per day = 2 days_until_stockout
        for i in range(30):
            sale = SalesActivity(
                product_id=p1.id, 
                warehouse_id=w1.id, 
                quantity_sold=2, 
                sold_at=datetime.utcnow() - timedelta(days=i)
            )
            db.session.add(sale)

        db.session.commit()
        print("Database seeded!")

if __name__ == '__main__':
    seed()
