# # def get_db():
# #     db = Database("mysql+pymysql://satyam:admin@localhost/dele")
# #     for session in db.get_session():
# #         yield session

# from sqlalchemy import create_engine, text

# db_url = "mysql+pymysql://satyam:admin@localhost/dele"

# engine = create_engine(db_url)

# try:
#     with engine.connect() as conn:
#         result = conn.execute(text("SELECT * from company"))
#         for row in result:
#             print(row)

#         print("✅ Connection successful:", result.scalar())
# except Exception as e:
#     print(" Connection failed:", e)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import os 

DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://satyam:admin@localhost/dele")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
