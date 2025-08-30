from sqlalchemy import Column, Integer, String, Text, REAL, Boolean, DateTime, Time, Date, ForeignKey
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class Customer(Base):
    __tablename__ = 'customers'
    customer_id = Column(Integer, primary_key=True)
    first_name = Column(String(100))
    last_name = Column(String(100))

class Address(Base):
    __tablename__ = 'addresses'
    address_id = Column(Integer, primary_key=True)
    delivery_address1 = Column(Text)
    delivery_address2 = Column(Text, nullable=True)
    delivery_city = Column(String(100))
    delivery_zip_code = Column(String(20))

class Item(Base):
    __tablename__ = 'items'
    item_id = Column(Integer, primary_key=True)
    sku = Column(String(50), unique=True)
    item_name = Column(String(200))
    item_category = Column(String(50))  # Pizza, Sides, Desserts, Beverages
    item_size = Column(String(10))      # S/M/L
    item_price = Column(REAL)

class Ingredient(Base):
    __tablename__ = 'ingredients'
    ing_id = Column(Integer, primary_key=True)
    ing_name = Column(String(200))
    ing_weight = Column(REAL)  # package weight in grams
    ing_price = Column(REAL)   # price per package

class Recipe(Base):
    __tablename__ = 'recipe'
    recipe_id = Column(String(50), primary_key=True)  # equals items.sku
    ing_id = Column(Integer, ForeignKey('ingredients.ing_id'), primary_key=True)
    quantity = Column(REAL)  # weight/amount per pizza

class Inventory(Base):
    __tablename__ = 'inventory'
    inventory_id = Column(Integer, primary_key=True)
    ing_id = Column(Integer, ForeignKey('ingredients.ing_id'))
    quantity = Column(REAL)  # count of packages

class Staff(Base):
    __tablename__ = 'staff'
    staff_id = Column(Integer, primary_key=True)
    first_name = Column(String(100))
    last_name = Column(String(100))
    position = Column(String(100))
    hourly_rate = Column(REAL)

class Shift(Base):
    __tablename__ = 'shift'
    shift_id = Column(Integer, primary_key=True)
    day_of_week = Column(String(20))
    start_time = Column(Time)
    end_time = Column(Time)

class Rota(Base):
    __tablename__ = 'rota'
    row_id = Column(Integer, primary_key=True)
    shift_id = Column(Integer, ForeignKey('shift.shift_id'))
    date = Column(Date, index=True)
    staff_id = Column(Integer, ForeignKey('staff.staff_id'))

class Order(Base):
    __tablename__ = 'orders'
    row_id = Column(Integer, primary_key=True)
    order_id = Column(String(50), index=True)
    created_at = Column(DateTime, index=True)
    item_id = Column(Integer, ForeignKey('items.item_id'))
    quantity = Column(Integer, nullable=False)
    customer_id = Column(Integer, ForeignKey('customers.customer_id'))
    delivery = Column(Boolean)  # true=delivery, false=pickup
    address_id = Column(Integer, ForeignKey('addresses.address_id'))
