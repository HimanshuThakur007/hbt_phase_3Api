import os
from dotenv import load_dotenv
load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASS = os.getenv("DB_PASS", "root")
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = os.getenv("DB_PORT", "8889")
    DB_NAME = os.getenv("DB_NAME", "market99_db")

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    EXTERNAL_API_URL = os.getenv("EXTERNAL_API_URL")
    EXTERNAL_API_ACCESS_KEY = os.getenv("EXTERNAL_API_ACCESS_KEY")
    EXTERNAL_API_ACCESS_KEY2 = os.getenv("EXTERNAL_API_ACCESS_KEY2")

    # HBT Exclusion API
    HBT_EXCLUSION_API_URL = os.getenv(
        "HBT_EXCLUSION_API_URL", "https://market99.tech/api/hbt_exclusion")
    HBT_EXCLUSION_API_KEY = os.getenv("HBT_EXCLUSION_API_KEY")

    # FTP Configuration
    FTP_HOST = os.getenv("FTP_HOST", "ftp.market99.org.in")
    FTP_USER = os.getenv("FTP_USER", "report@market99.org.in")
    FTP_PASS = os.getenv("FTP_PASS", "Report@m99#")
