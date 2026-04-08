# StockFlow - Inventory Management System Case Study

This repository contains the solution for the Backend Engineering Intern Case Study.

## Part 1: Code Review & Debugging

### Identified Issues
1. **Atomicity (Transactional Integrity):** The code performs two separate `db.session.commit()` calls. If the second commit (Inventory) fails, the first one (Product) remains in the database, leading to orphaned products without inventory records.
2. **Missing Error Handling & Validation:** The code assumes all required keys exist in `request.json`. A missing key will trigger a 500 Internal Server Error. There is also no handling for database integrity errors (e.g., duplicate SKUs).
3. **SKU Uniqueness:** Although the requirement states SKUs must be unique, there is no explicit check or graceful error handling for collisions.
4. **Data Type Handling:** Prices are handled as raw input; for financial data, `Decimal` types should be used to avoid floating-point inaccuracies.
5. **Coupling:** The logic for creating a product and its initial inventory is tightly coupled.

### Fixed Version (Python/Flask)
```python
from flask import request, jsonify
from sqlalchemy.exc import IntegrityError
from decimal import Decimal, InvalidOperation

@app.route('/api/products', methods=['POST'])
def create_product():
    data = request.json or {}
    
    # 1. Validation
    required_fields = ['name', 'sku', 'price', 'warehouse_id', 'initial_quantity']
    for field in required_fields:
        if field not in data:
            return jsonify({"error": f"Missing required field: {field}"}), 400

    try:
        # Convert price to Decimal
        price = Decimal(str(data['price']))
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Invalid price format"}), 400

    try:
        # 2. Use a single transaction for both operations
        product = Product(
            name=data['name'],
            sku=data['sku'],
            price=price,
            warehouse_id=data['warehouse_id'] # Optional: might belong to multiple
        )
        db.session.add(product)
        # Flush to get product.id without committing
        db.session.flush() 
        
        inventory = Inventory(
            product_id=product.id,
            warehouse_id=data['warehouse_id'],
            quantity=data['initial_quantity']
        )
        db.session.add(inventory)
        
        # Commit both at once
        db.session.commit()
        
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "SKU already exists or database constraint violation"}), 409
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
    
    return jsonify({"message": "Product created", "product_id": product.id}), 201
```

---

## Part 2: Database Design

### Schema Design (SQL DDL)
```sql
-- Companies & Warehouses
CREATE TABLE companies (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE warehouses (
    id SERIAL PRIMARY KEY,
    company_id INTEGER REFERENCES companies(id),
    name VARCHAR(255) NOT NULL,
    location TEXT
);

-- Products & Categories
CREATE TABLE product_types (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    default_low_stock_threshold INTEGER DEFAULT 10
);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    sku VARCHAR(100) UNIQUE NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    type_id INTEGER REFERENCES product_types(id),
    is_bundle BOOLEAN DEFAULT FALSE,
    company_id INTEGER REFERENCES companies(id)
);

-- Bundle Relationship
CREATE TABLE product_bundles (
    bundle_id INTEGER REFERENCES products(id),
    component_id INTEGER REFERENCES products(id),
    quantity INTEGER NOT NULL,
    PRIMARY KEY (bundle_id, component_id)
);

-- Inventory Management
CREATE TABLE inventory (
    id SERIAL PRIMARY KEY,
    product_id INTEGER REFERENCES products(id),
    warehouse_id INTEGER REFERENCES warehouses(id),
    quantity INTEGER DEFAULT 0,
    custom_threshold INTEGER, -- Overrides product_type threshold
    UNIQUE(product_id, warehouse_id)
);

CREATE TABLE inventory_logs (
    id SERIAL PRIMARY KEY,
    inventory_id INTEGER REFERENCES inventory(id),
    change_amount INTEGER NOT NULL,
    reason VARCHAR(255), -- 'sale', 'restock', 'return', 'adjustment'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Suppliers
CREATE TABLE suppliers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    contact_email VARCHAR(255)
);

CREATE TABLE product_suppliers (
    product_id INTEGER REFERENCES products(id),
    supplier_id INTEGER REFERENCES suppliers(id),
    PRIMARY KEY (product_id, supplier_id)
);

-- Sales Activity (for Low Stock Alert logic)
CREATE TABLE sales_activity (
    id SERIAL PRIMARY KEY,
    product_id INTEGER REFERENCES products(id),
    warehouse_id INTEGER REFERENCES warehouses(id),
    quantity_sold INTEGER,
    sold_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Identified Gaps
1. **Definition of "Recent Sales Activity":** How do we define "recent" (e.g., 7 days, 30 days)?
2. **Threshold Hierarchy:** Does a warehouse-specific threshold take precedence over a product-type threshold?
3. **Multi-Currency Support:** Does the platform need to handle different currencies for prices?
4. **User Permissions:** How are users linked to companies/warehouses for access control?

---

## Part 3: API Implementation

### Assumptions
1. "Recent Sales Activity" is defined as any sale within the last 30 days.
2. Low stock threshold is checked at the **Warehouse** level.
3. If a product has no `custom_threshold` in the inventory table, it falls back to the `default_low_stock_threshold` of its `ProductType`.
4. `days_until_stockout` is estimated based on average sales per day over the last 30 days.

### Setup Instructions
1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Configure PostgreSQL:**
   Update the `DATABASE_URL` in `app.py` with your credentials:
   ```python
   DATABASE_URL = "postgresql://your_user:your_password@localhost:5432/your_db"
   ```
3. **Seed the database:**
   Run the seeding script to create tables and mock data:
   ```bash
   python seed.py
   ```
4. **Run the server:**
   ```bash
   python app.py
   ```
5. **Test the endpoint:**
   Open your browser or use `curl`:
   `http://127.0.0.1:5000/api/companies/1/alerts/low-stock`
