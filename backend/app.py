from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
from db import get_db, init_database
from etl.load_excel import load_all_data
import uvicorn

app = FastAPI(title="PizzaOps API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    init_database()

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/etl/reset")
async def reset_database():
    init_database()
    return {"message": "Database reset successfully"}

@app.post("/etl/load")
async def load_data():
    try:
        results = load_all_data()
        return {"message": "Data loaded successfully", "counts": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/orders/kpis")
async def get_orders_kpis(db: Session = Depends(get_db)):
    q = text("""
        SELECT 
            COUNT(DISTINCT order_id) as total_orders,
            SUM(item_price * quantity) as total_sales,
            SUM(quantity) as total_items,
            CASE WHEN COUNT(DISTINCT order_id) > 0 
                 THEN SUM(item_price * quantity) / COUNT(DISTINCT order_id) 
                 ELSE 0 END as average_order_value
        FROM orders_view
    """)
    r = db.execute(q).fetchone()
    return dict(total_orders=r.total_orders or 0, total_sales=r.total_sales or 0,
                total_items=r.total_items or 0, average_order_value=r.average_order_value or 0)

@app.get("/orders/sales-by-category")
async def get_sales_by_category(db: Session = Depends(get_db)):
    q = text("""
        SELECT item_category as category, SUM(item_price * quantity) as total_sales
        FROM orders_view GROUP BY item_category ORDER BY total_sales DESC
    """)
    rows = db.execute(q).fetchall()
    return [{"category": x.category, "total_sales": x.total_sales} for x in rows]

@app.get("/orders/top-items")
async def get_top_items(limit: int = 10, db: Session = Depends(get_db)):
    q = text("""
        SELECT item_name, SUM(item_price * quantity) as total_sales
        FROM orders_view GROUP BY item_name ORDER BY total_sales DESC LIMIT :limit
    """)
    rows = db.execute(q, {"limit": limit}).fetchall()
    return [{"item_name": x.item_name, "total_sales": x.total_sales} for x in rows]

@app.get("/orders/by-hour")
async def get_orders_by_hour(db: Session = Depends(get_db)):
    q = text("""
        SELECT CAST(strftime('%H', created_at) AS INTEGER) as hour,
               COUNT(DISTINCT order_id) as total_orders,
               SUM(item_price * quantity) as total_sales
        FROM orders_view WHERE created_at IS NOT NULL
        GROUP BY CAST(strftime('%H', created_at) AS INTEGER) ORDER BY hour
    """)
    rows = db.execute(q).fetchall()
    return [{"hour": x.hour, "total_orders": x.total_orders, "total_sales": x.total_sales} for x in rows]

@app.get("/orders/map")
async def get_orders_map(db: Session = Depends(get_db)):
    q = text("""
        SELECT 
          delivery_address1 || ', ' || delivery_city || ', ' || delivery_zip_code || ', United States' as full_address,
          SUM(item_price * quantity) as total_sales,
          COUNT(DISTINCT order_id) as order_count
        FROM orders_view
        WHERE delivery = 1 AND delivery_address1 IS NOT NULL
        GROUP BY delivery_address1, delivery_city, delivery_zip_code
        ORDER BY total_sales DESC
    """)
    rows = db.execute(q).fetchall()
    return [{"full_address": x.full_address, "total_sales": x.total_sales, "order_count": x.order_count} for x in rows]

@app.get("/orders/delivery-split")
async def get_delivery_split(db: Session = Depends(get_db)):
    q = text("""SELECT delivery, COUNT(DISTINCT order_id) as orders FROM orders_view GROUP BY delivery""")
    rows = db.execute(q).fetchall()
    return [{"delivery": bool(x.delivery), "orders": x.orders} for x in rows]

@app.get("/inventory/ingredient-costs")
async def get_ingredient_costs(db: Session = Depends(get_db)):
    q = text("""
        SELECT ing_name, SUM(ordered_weight) as total_quantity, SUM(ingredient_cost) as total_cost
        FROM stock_cost_view GROUP BY ing_name ORDER BY total_cost DESC
    """)
    rows = db.execute(q).fetchall()
    return [{"ing_name": x.ing_name, "total_quantity": x.total_quantity, "total_cost": x.total_cost} for x in rows]

@app.get("/inventory/pizza-costs")
async def get_pizza_costs(db: Session = Depends(get_db)):
    q = text("""
        SELECT item_name, SUM(ingredient_cost) as cost_of_pizza
        FROM stock_cost_view WHERE item_name LIKE '%Pizza%'
        GROUP BY item_name ORDER BY cost_of_pizza DESC
    """)
    rows = db.execute(q).fetchall()
    return [{"item_name": x.item_name, "cost_of_pizza": x.cost_of_pizza} for x in rows]

@app.get("/inventory/remaining")
async def get_inventory_remaining(db: Session = Depends(get_db)):
    q = text("""SELECT ing_name, percent_remaining FROM stock_remaining_view ORDER BY percent_remaining ASC""")
    rows = db.execute(q).fetchall()
    return [{"ing_name": x.ing_name, "percent_remaining": x.percent_remaining} for x in rows]

@app.get("/staff/summary")
async def get_staff_summary(date: str = None, db: Session = Depends(get_db)):
    if date:
        q = text("""SELECT SUM(staff_cost) as total_staff_cost, SUM(hours_in_shift) as total_hours
                    FROM staff_cost_view WHERE date = :d""")
        r = db.execute(q, {"d": date}).fetchone()
    else:
        q = text("""SELECT SUM(staff_cost) as total_staff_cost, SUM(hours_in_shift) as total_hours FROM staff_cost_view""")
        r = db.execute(q).fetchone()
    return {"total_staff_cost": r.total_staff_cost or 0, "total_hours": r.total_hours or 0}

@app.get("/staff/by-person")
async def get_staff_by_person(date: str = None, db: Session = Depends(get_db)):
    if date:
        q = text("""SELECT first_name,last_name,start_time,end_time,hours_in_shift,hourly_rate,staff_cost
                    FROM staff_cost_view WHERE date=:d ORDER BY staff_cost DESC""")
        rows = db.execute(q, {"d": date}).fetchall()
    else:
        q = text("""SELECT first_name,last_name,start_time,end_time,hours_in_shift,hourly_rate,staff_cost
                    FROM staff_cost_view ORDER BY staff_cost DESC""")
        rows = db.execute(q).fetchall()
    return [{
        "first_name": x.first_name, "last_name": x.last_name,
        "start_time": str(x.start_time) if x.start_time else None,
        "end_time": str(x.end_time) if x.end_time else None,
        "hours_in_shift": x.hours_in_shift, "hourly_rate": x.hourly_rate, "staff_cost": x.staff_cost
    } for x in rows]

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
