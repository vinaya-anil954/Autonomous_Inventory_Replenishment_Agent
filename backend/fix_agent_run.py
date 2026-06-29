from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    db.execute(text("ALTER TABLE agent_run ADD COLUMN IF NOT EXISTS errors JSON NOT NULL DEFAULT '[]'"))
    db.commit()
    print("Column 'errors' added to agent_run successfully")
    
    # Verify
    result = db.execute(text("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='agent_run' ORDER BY ordinal_position"))
    for row in result:
        print(f"  {row[0]}: {row[1]}")
except Exception as e:
    db.rollback()
    print("Error:", e)
finally:
    db.close()
