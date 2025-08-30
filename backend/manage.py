import sys, os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from db import init_database, engine
from etl.load_excel import load_all_data
from models import Base
import argparse

def reset_database():
    print("Resetting database...")
    Base.metadata.drop_all(bind=engine)
    init_database()
    print("Database reset complete")

def load_data():
    print("Loading data from Excel files...")
    res = load_all_data()
    print("Data loading complete")
    return res

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["reset-db", "load-all"])
    args = p.parse_args()
    if args.command == "reset-db": reset_database()
    elif args.command == "load-all": load_data()
