import os
import json
import re
import pandas as pd
from datetime import datetime, time, date
from sqlalchemy.orm import Session
from db import SessionLocal
from models import *

# -----------------------------
# Helpers
# -----------------------------

def load_id_map():
    try:
        with open('data/_id_map.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_id_map(m):
    os.makedirs('data', exist_ok=True)
    with open('data/_id_map.json', 'w') as f:
        json.dump(m, f)

def safe_cast_datetime(v):
    if pd.isna(v):
        return None
    if isinstance(v, str):
        for fmt in ('%Y-%m-%d %H:%M:%S', '%m/%d/%Y %H:%M'):
            try:
                return datetime.strptime(v, fmt)
            except Exception:
                pass
        return None
    return v

def safe_cast_date(v):
    if pd.isna(v):
        return None
    if isinstance(v, str):
        for fmt in ('%Y-%m-%d', '%m/%d/%Y'):
            try:
                return datetime.strptime(v, fmt).date()
            except Exception:
                pass
        return None
    return v

def safe_cast_time(v):
    if pd.isna(v):
        return None
    if isinstance(v, str):
        for fmt in ('%H:%M:%S', '%H:%M'):
            try:
                return datetime.strptime(v, fmt).time()
            except Exception:
                pass
        return None
    return v

def safe_bool(v):
    if pd.isna(v):
        return False
    if isinstance(v, str):
        return v.strip().lower() in ['true', '1', 'delivery', 'yes', 'y']
    return bool(v)

def _clean_cols(df):
    df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_')
    return df

def to_int_id(v, default=None):
    """
    Convert IDs like 'ING001' or 'sh0005' to integers (1, 5).
    Returns default if no digits found / value empty.
    """
    if v is None or pd.isna(v):
        return default
    s = str(v)
    digits = re.sub(r'\D', '', s)
    return int(digits) if digits else default

# -----------------------------
# Loaders
# -----------------------------

def load_customers():
    try:
        df = _clean_cols(pd.read_excel('data/Customer_table_generated.xlsx'))
        db = SessionLocal()
        try:
            db.query(Customer).delete()
            c = 0
            for _, r in df.iterrows():
                obj = Customer(
                    customer_id=int(r.get('customer_id')) if pd.notna(r.get('customer_id')) else c + 1,
                    first_name=str(r.get('first_name') or r.get('firstname') or '').strip() or None,
                    last_name=str(r.get('last_name') or r.get('lastname') or '').strip() or None
                )
                db.add(obj)
                c += 1
            db.commit()
            print(f'Loaded {c} customers')
            return c
        finally:
            db.close()
    except Exception as e:
        print('Error loading customers:', e)
        return 0

def load_items():
    try:
        df = _clean_cols(pd.read_excel('data/Menu_item_table.xlsx'))
        db = SessionLocal()
        try:
            db.query(Item).delete()
            c = 0
            for _, r in df.iterrows():
                # accept MI001-style ids, or plain ints; fall back to sequence
                id_raw = r.get('item_id') if pd.notna(r.get('item_id')) else r.get('sku')
                item_id = to_int_id(id_raw, c + 1)

                # keep a human SKU string; if none, synthesize one
                sku = str(id_raw).strip() if id_raw and str(id_raw).strip() else f"SKU_{item_id}"

                obj = Item(
                    item_id=item_id,
                    sku=sku,
                    item_name=str(r.get('item_name') or r.get('name') or '').strip(),
                    item_category=str(r.get('item_category') or r.get('category') or '').strip(),
                    item_size=str(r.get('item_size') or r.get('size') or '').strip(),
                    item_price=float(r.get('item_price') if pd.notna(r.get('item_price')) else r.get('price') or 0.0)
                )
                db.add(obj)
                c += 1

            db.commit()
            print(f'Loaded {c} items')
            return c
        finally:
            db.close()
    except Exception as e:
        print('Error loading items:', e)
        return 0


def load_ingredients():
    try:
        df = _clean_cols(pd.read_excel('data/Ingredient_table.xlsx'))
        db = SessionLocal()
        try:
            db.query(Ingredient).delete()
            c = 0
            for _, r in df.iterrows():
                obj = Ingredient(
                    ing_id=to_int_id(
                        r.get('ing_id') if pd.notna(r.get('ing_id')) else r.get('ingredient_id'),
                        c + 1
                    ),
                    ing_name=str(r.get('ing_name') or r.get('ingredient_name') or r.get('name') or '').strip(),
                    ing_weight=float(r.get('ing_weight') if pd.notna(r.get('ing_weight')) else r.get('weight') or 0),
                    ing_price=float(r.get('ing_price') if pd.notna(r.get('ing_price')) else r.get('price') or 0)
                )
                db.add(obj)
                c += 1
            db.commit()
            print(f'Loaded {c} ingredients')
            return c
        finally:
            db.close()
    except Exception as e:
        print('Error loading ingredients:', e)
        return 0

def _parse_recipe_qty(val, ing_id, ing_weight_map):
    """
    Accepts values like:
      "100g", "0.1 kg", "1 pack", "100g, 30g", "1.5 packs"
    Returns grams (float). Unknown units default to grams.
    """
    if pd.isna(val):
        return 0.0

    s = str(val).lower()
    # split combined values like "100g, 30g" or "100g + 30g"
    parts = re.split(r'[,+/]| and ', s)
    total = 0.0

    for p in parts:
        p = p.strip()
        if not p:
            continue

        # find the first number in the substring
        m = re.search(r'([0-9]*\.?[0-9]+)', p)
        if not m:
            continue
        n = float(m.group(1))

        if 'pack' in p:
            # convert "pack(s)" to grams using the ingredient's pack weight
            pack_g = float(ing_weight_map.get(ing_id, 0.0))
            total += n * pack_g
        elif 'kg' in p:
            total += n * 1000.0
        elif 'g' in p:
            total += n
        else:
            # no unit? assume grams
            total += n

    return total


def load_recipe():
    """Load recipe from Excel with unit parsing and merge duplicate (recipe_id, ing_id) rows."""
    try:
        df = _clean_cols(pd.read_excel('data/Recipe_table.xlsx'))
        db = SessionLocal()
        try:
            db.query(Recipe).delete()

            # map: ing_id -> pack weight (grams)
            ing_weights = {
                ing.ing_id: float(ing.ing_weight or 0.0)
                for ing in db.query(Ingredient).all()
            }

            # aggregate quantities per (recipe_id, ing_id)
            totals = {}  # key: (recipe_id, ing_id) -> grams float
            for _, r in df.iterrows():
                recipe_id = str(r.get('recipe_id') or r.get('sku') or '').strip()
                if not recipe_id:
                    continue

                ing_id_raw = r.get('ing_id') if pd.notna(r.get('ing_id')) else r.get('ingredient_id')
                if pd.isna(ing_id_raw):
                    continue
                try:
                    ing_id = int(re.sub(r'\D', '', str(ing_id_raw)) or 0)
                except Exception:
                    continue
                if ing_id == 0:
                    continue

                qty_raw = r.get('quantity')
                qty = _parse_recipe_qty(qty_raw, ing_id, ing_weights)  # returns grams float
                key = (recipe_id, ing_id)
                totals[key] = totals.get(key, 0.0) + float(qty or 0.0)

            # insert aggregated rows
            for (recipe_id, ing_id), qty in totals.items():
                db.add(Recipe(recipe_id=recipe_id, ing_id=ing_id, quantity=qty))

            db.commit()
            print(f"Loaded {len(totals)} recipe entries")
            return len(totals)
        finally:
            db.close()
    except Exception as e:
        print("Error loading recipe:", e)
        return 0



def load_inventory():
    try:
        df = _clean_cols(pd.read_excel('data/Inventory_table.xlsx'))
        db = SessionLocal()
        try:
            db.query(Inventory).delete()
            c = 0
            for _, r in df.iterrows():
                obj = Inventory(
                    inventory_id=int(r.get('inventory_id')) if pd.notna(r.get('inventory_id')) else c + 1,
                    ing_id=to_int_id(
                        r.get('ing_id') if pd.notna(r.get('ing_id')) else r.get('ingredient_id'),
                        0
                    ),
                    quantity=float(r.get('quantity') or 0)
                )
                db.add(obj)
                c += 1
            db.commit()
            print(f'Loaded {c} inventory entries')
            return c
        finally:
            db.close()
    except Exception as e:
        print('Error loading inventory:', e)
        return 0

def load_staff():
    try:
        data = [
            {'staff_id': 1, 'first_name': 'John', 'last_name': 'Manager', 'position': 'Manager', 'hourly_rate': 25.0},
            {'staff_id': 2, 'first_name': 'Jane', 'last_name': 'Cook', 'position': 'Cook', 'hourly_rate': 18.0},
            {'staff_id': 3, 'first_name': 'Bob',  'last_name': 'Driver',  'position': 'Driver',  'hourly_rate': 15.0},
        ]
        db = SessionLocal()
        try:
            db.query(Staff).delete()
            for d in data:
                db.add(Staff(**d))
            db.commit()
            print(f'Loaded {len(data)} staff')
            return len(data)
        finally:
            db.close()
    except Exception as e:
        print('Error loading staff:', e)
        return 0

def load_shifts():
    try:
        df = _clean_cols(pd.read_excel('data/Shift_table.xlsx'))
        db = SessionLocal()
        try:
            db.query(Shift).delete()
            c = 0
            for _, r in df.iterrows():
                obj = Shift(
                    shift_id=to_int_id(r.get('shift_id'), c + 1),
                    day_of_week=str(r.get('day_of_week') or '').strip(),
                    start_time=safe_cast_time(r.get('start_time')),
                    end_time=safe_cast_time(r.get('end_time'))
                )
                db.add(obj)
                c += 1
            db.commit()
            print(f'Loaded {c} shifts')
            return c
        finally:
            db.close()
    except Exception as e:
        print('Error loading shifts:', e)
        # fallback sample
        db = SessionLocal()
        try:
            db.query(Shift).delete()
            samples = [
                Shift(shift_id=1, day_of_week='Monday',    start_time=time(9, 0), end_time=time(17, 0)),
                Shift(shift_id=2, day_of_week='Tuesday',   start_time=time(9, 0), end_time=time(17, 0)),
                Shift(shift_id=3, day_of_week='Wednesday', start_time=time(9, 0), end_time=time(17, 0)),
            ]
            for s in samples:
                db.add(s)
            db.commit()
            print('Created 3 sample shifts')
            return 3
        finally:
            db.close()

def load_rota():
    try:
        df = _clean_cols(pd.read_excel('data/Rota_table.xlsx'))
        db = SessionLocal()
        try:
            db.query(Rota).delete()
            c = 0
            for _, r in df.iterrows():
                obj = Rota(
                    row_id=int(r.get('row_id')) if pd.notna(r.get('row_id')) else c + 1,
                    shift_id=to_int_id(r.get('shift_id')),
                    staff_id=to_int_id(r.get('staff_id')),
                    date=safe_cast_date(r.get('date'))
                )
                db.add(obj)
                c += 1
            db.commit()
            print(f'Loaded {c} rota entries')
            return c
        finally:
            db.close()
    except Exception as e:
        print('Error loading rota:', e)
        db = SessionLocal()
        try:
            db.query(Rota).delete()
            samples = [
                Rota(row_id=1, shift_id=1, staff_id=1, date=date(2024, 1, 15)),
                Rota(row_id=2, shift_id=2, staff_id=2, date=date(2024, 1, 16)),
                Rota(row_id=3, shift_id=3, staff_id=3, date=date(2024, 1, 17)),
            ]
            for r in samples:
                db.add(r)
            db.commit()
            print('Created 3 sample rota entries')
            return 3
        finally:
            db.close()

def load_orders():
    import re
    try:
        df = _clean_cols(pd.read_excel('data/Stripped_down_table_filled.xlsx'))

        def norm(s):
            if s is None or (isinstance(s,float) and pd.isna(s)): return None
            s = str(s).strip().lower()
            s = re.sub(r'[^a-z0-9]+', '', s)  # remove spaces/punct
            return s or None

        # VERY broad guesses for column names
        sku_cols  = [
            'sku','item_sku','menu_sku','code','itemcode','item_code','product_code',
            'productcode','plu','poscode','pos_code'
        ]
        name_cols = [
            'item_name','menu_item','item','name','product','product_name','menuitem',
            'description','itemdescription','item_description'
        ]

        db = SessionLocal()
        try:
            # Build item lookups
            items = db.query(Item).all()
            by_sku  = { norm(i.sku): i.item_id for i in items if norm(i.sku) }
            by_name = { norm(i.item_name): i.item_id for i in items if norm(i.item_name) }

            db.query(Order).delete()
            db.query(Address).delete()

            addr_cache = {}
            addr_id = 1
            c = 0
            matched_sku = 0
            matched_name = 0
            failed_rows = []

            # show columns once so we know what we got
            print("Orders columns:", list(df.columns))

            for _, r in df.iterrows():
                # ---------- address (only for delivery) ----------
                address_id = None
                if safe_bool(r.get('delivery', False)):
                    key = (
                        str(r.get('delivery_address1','')).strip(),
                        str(r.get('delivery_city','')).strip(),
                        str(r.get('delivery_zip_code','')).strip()
                    )
                    if key[0]:
                        if key not in addr_cache:
                            addr = Address(
                                address_id=addr_id,
                                delivery_address1=key[0],
                                delivery_address2=str(r.get('delivery_address2') or '').strip() or None,
                                delivery_city=key[1],
                                delivery_zip_code=key[2]
                            )
                            db.add(addr)
                            addr_cache[key] = addr_id
                            address_id = addr_id
                            addr_id += 1
                        else:
                            address_id = addr_cache[key]

                # ---------- resolve item_id ----------
                item_id = None

                # 1) Try by SKU
                sku_val_raw = next((r.get(col) for col in sku_cols if col in df.columns and pd.notna(r.get(col)) and str(r.get(col)).strip()), None)
                sku_val = norm(sku_val_raw)
                if sku_val and sku_val in by_sku:
                    item_id = by_sku[sku_val]
                    matched_sku += 1

                # 2) Try by Name
                if item_id is None:
                    name_val_raw = next((r.get(col) for col in name_cols if col in df.columns and pd.notna(r.get(col)) and str(r.get(col)).strip()), None)
                    name_val = norm(name_val_raw)
                    if name_val and name_val in by_name:
                        item_id = by_name[name_val]
                        matched_name += 1

                if item_id is None:
                    failed_rows.append({
                        'row_id': r.get('row_id'),
                        'sku_try': sku_val_raw,
                        'name_try': name_val_raw
                    })
                    # skip row if we still can't resolve
                    continue

                order = Order(
                    row_id=int(r.get('row_id')) if pd.notna(r.get('row_id')) else c+1,
                    order_id=str(r.get('order_id') or f'ORDER_{c+1}').strip(),
                    created_at=safe_cast_datetime(r.get('created_at')),
                    quantity=int(r.get('quantity') or 1),
                    delivery=safe_bool(r.get('delivery', False)),
                    address_id=address_id,
                    item_id=item_id,
                    customer_id=int(r.get('customer_id')) if pd.notna(r.get('customer_id')) else 1
                )
                db.add(order)
                c += 1

            db.commit()
            print(f'Loaded {c} orders and {len(addr_cache)} addresses')
            print(f'Matched by SKU:  {matched_sku}')
            print(f'Matched by name: {matched_name}')
            print(f'Failed to match: {len(failed_rows)}')
            if failed_rows:
                print('Examples of failed rows (up to 5):', failed_rows[:5])
            return c
        finally:
            db.close()
    except Exception as e:
        print('Error loading orders:', e)
        return 0



# -----------------------------
# Orchestrator
# -----------------------------

def load_all_data():
    print('Starting ETL...')
    results = {
        'customers': load_customers(),
        'items': load_items(),
        'ingredients': load_ingredients(),
        'recipe': load_recipe(),
        'inventory': load_inventory(),
        'staff': load_staff(),
        'shifts': load_shifts(),
        'rota': load_rota(),
        'orders': load_orders()
    }
    print('\nETL Summary:')
    for k, v in results.items():
        print(f'  {k}: {v}')
    return results