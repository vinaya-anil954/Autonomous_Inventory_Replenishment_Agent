from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    result = db.execute(text(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name='policy_document' ORDER BY ordinal_position"
    ))
    print("policy_document columns:")
    for row in result:
        print(f"  {row[0]}: {row[1]}")
    
    result2 = db.execute(text(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name='policy_chunk' ORDER BY ordinal_position"
    ))
    print("\npolicy_chunk columns:")
    for row in result2:
        print(f"  {row[0]}: {row[1]}")
finally:
    db.close()
