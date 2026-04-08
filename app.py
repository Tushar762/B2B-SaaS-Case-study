import os
from flask import Flask, jsonify
from models import db, Company, Warehouse, Product, Inventory, SalesActivity, Supplier, ProductType
from datetime import datetime, timedelta
from sqlalchemy import func

app = Flask(__name__)

# Configure PostgreSQL URI (Update with your credentials)
# Example: postgresql://username:password@localhost:5432/stockflow_db
DATABASE_URL = os.environ.get('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/stockflow')
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

@app.route('/api/companies/<int:company_id>/alerts/low-stock', methods=['GET'])
def get_low_stock_alerts(company_id):
    # 1. Verify company exists
    company = Company.query.get(company_id)
    if not company:
        return jsonify({"error": "Company not found"}), 404

    # 2. Get recent sales (last 30 days) to filter products with activity
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    
    # Subquery to find products with sales in the last 30 days for this company
    recent_sales_subquery = db.session.query(SalesActivity.product_id)\
        .join(Warehouse, SalesActivity.warehouse_id == Warehouse.id)\
        .filter(Warehouse.company_id == company_id)\
        .filter(SalesActivity.sold_at >= thirty_days_ago)\
        .distinct().subquery()

    # 3. Query inventory for this company's products that have recent sales
    # and are below their threshold
    inventory_items = db.session.query(Inventory)\
        .join(Product, Inventory.product_id == Product.id)\
        .join(Warehouse, Inventory.warehouse_id == Warehouse.id)\
        .join(ProductType, Product.type_id == ProductType.id)\
        .filter(Warehouse.company_id == company_id)\
        .filter(Inventory.product_id.in_(recent_sales_subquery))\
        .all()

    alerts = []
    for item in inventory_items:
        # Determine threshold (custom or default)
        threshold = item.custom_threshold if item.custom_threshold is not None else item.product.type.default_threshold
        
        if item.quantity <= threshold:
            # 4. Calculate days until stockout
            # Get total sales for this specific product in this warehouse in the last 30 days
            total_sales = db.session.query(func.sum(SalesActivity.quantity_sold))\
                .filter(SalesActivity.product_id == item.product_id)\
                .filter(SalesActivity.warehouse_id == item.warehouse_id)\
                .filter(SalesActivity.sold_at >= thirty_days_ago)\
                .scalar() or 0
            
            avg_daily_sales = total_sales / 30.0
            
            if avg_daily_sales > 0:
                days_until_stockout = int(item.quantity / avg_daily_sales)
            else:
                days_until_stockout = None # No recent sales, can't estimate

            # 5. Get supplier info (assuming one main supplier for simplicity, or taking the first)
            supplier = item.product.suppliers[0] if item.product.suppliers else None
            
            alerts.append({
                "product_id": item.product.id,
                "product_name": item.product.name,
                "sku": item.product.sku,
                "warehouse_id": item.warehouse_id,
                "warehouse_name": item.warehouse.name,
                "current_stock": item.quantity,
                "threshold": threshold,
                "days_until_stockout": days_until_stockout,
                "supplier": {
                    "id": supplier.id,
                    "name": supplier.name,
                    "contact_email": supplier.contact_email
                } if supplier else None
            })

    return jsonify({
        "alerts": alerts,
        "total_alerts": len(alerts)
    })

if __name__ == '__main__':
    # Create tables (only for demonstration/initial setup)
    # with app.app_context():
    #     db.create_all()
    app.run(debug=True)
