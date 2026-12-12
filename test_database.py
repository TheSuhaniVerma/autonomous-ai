from backend.database import Base, engine
from backend.models.entities import Issue, Message, AuditLog

Base.metadata.create_all(bind=engine)

print("Database created successfully!")

for table in Base.metadata.sorted_tables:
    print("-", table.name)