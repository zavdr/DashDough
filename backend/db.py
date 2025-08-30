from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from models import Base

DATABASE_URL = "sqlite:///./pizzaops.db"
engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

def init_database():
    Base.metadata.create_all(bind=engine)
    create_views()

def create_views():
    views_sql = """
    CREATE VIEW IF NOT EXISTS orders_view AS
    SELECT 
        o.order_id, o.created_at, o.quantity, i.item_price, i.item_name, i.item_category,
        o.delivery, a.delivery_address1, a.delivery_address2, a.delivery_city, a.delivery_zip_code
    FROM orders o
    JOIN items i ON o.item_id = i.item_id
    LEFT JOIN addresses a ON o.address_id = a.address_id;

    CREATE VIEW IF NOT EXISTS stock_cost_view AS
    SELECT 
        i.item_name,
        ing.ing_id,
        ing.ing_name,
        SUM(o.quantity) as order_quantity,
        r.quantity as recipe_quantity,
        SUM(o.quantity) * r.quantity as ordered_weight,
        ing.ing_price / ing.ing_weight as unit_cost,
        (ing.ing_price / ing.ing_weight) * (SUM(o.quantity) * r.quantity) as ingredient_cost,
        ing.ing_weight,
        ing.ing_price
    FROM orders o
    JOIN items i ON o.item_id = i.item_id
    JOIN recipe r ON i.sku = r.recipe_id
    JOIN ingredients ing ON r.ing_id = ing.ing_id
    GROUP BY i.item_name, ing.ing_id, ing.ing_name, r.quantity, ing.ing_weight, ing.ing_price;

    CREATE VIEW IF NOT EXISTS stock_remaining_view AS
    SELECT 
        ing.ing_id,
        ing.ing_name,
        inv.quantity * ing.ing_weight as total_inventory_weight,
        COALESCE(cost.total_ordered_weight, 0) as ordered_weight,
        (inv.quantity * ing.ing_weight) - COALESCE(cost.total_ordered_weight, 0) as remaining_weight,
        CASE 
            WHEN (inv.quantity * ing.ing_weight) > 0 
            THEN ((inv.quantity * ing.ing_weight) - COALESCE(cost.total_ordered_weight, 0)) / (inv.quantity * ing.ing_weight)
            ELSE 0 
        END as percent_remaining
    FROM ingredients ing
    JOIN inventory inv ON ing.ing_id = inv.ing_id
    LEFT JOIN (
        SELECT ing_id, SUM(ordered_weight) as total_ordered_weight
        FROM stock_cost_view
        GROUP BY ing_id
    ) cost ON ing.ing_id = cost.ing_id;

    CREATE VIEW IF NOT EXISTS staff_cost_view AS
    SELECT 
        r.date,
        s.first_name,
        s.last_name,
        sh.start_time,
        sh.end_time,
        CAST(
            (CAST(strftime('%H', sh.end_time) AS REAL) * 60 + 
             CAST(strftime('%M', sh.end_time) AS REAL) -
             CAST(strftime('%H', sh.start_time) AS REAL) * 60 - 
             CAST(strftime('%M', sh.start_time) AS REAL)) / 60.0 AS REAL
        ) as hours_in_shift,
        s.hourly_rate,
        CAST(
            (CAST(strftime('%H', sh.end_time) AS REAL) * 60 + 
             CAST(strftime('%M', sh.end_time) AS REAL) -
             CAST(strftime('%H', sh.start_time) AS REAL) * 60 - 
             CAST(strftime('%M', sh.start_time) AS REAL)) / 60.0 * s.hourly_rate AS REAL
        ) as staff_cost
    FROM rota r
    JOIN shift sh ON r.shift_id = sh.shift_id
    JOIN staff s ON r.staff_id = s.staff_id;
    """
    with engine.begin() as conn:
        for stmt in views_sql.split(';'):
            if stmt.strip():
                conn.execute(text(stmt))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
