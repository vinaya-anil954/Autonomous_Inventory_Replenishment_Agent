from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    result = db.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name"))
    tables = [r[0] for r in result]
    print("Tables:", tables)
    
    result2 = db.execute(text("SELECT typname FROM pg_type WHERE typcategory='E' ORDER BY typname"))
    enums = [r[0] for r in result2]
    print("Enums:", enums)
finally:
    db.close()
