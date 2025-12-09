# test_fix.py
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

load_dotenv()

# Print what your env vars actually are (for debugging)
print("DB_USER:", repr(os.getenv("DB_USER")))  # Should show 'root', not '99'
print("DB_HOST:", os.getenv("DB_HOST"))
print("Full URI:",
      f"mysql+pymysql://{os.getenv('DB_USER')}:{os.getenv('DB_PASS')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")

engine = create_engine(
    f"mysql+pymysql://{os.getenv('DB_USER')}:{os.getenv('DB_PASS')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

try:
    with engine.connect() as conn:
        result = conn.execute(text("SELECT VERSION()"))
        version = result.scalar()
        print(f"✅ Connected! MySQL version: {version}")
except OperationalError as e:
    print("❌ Still failing:", e)
