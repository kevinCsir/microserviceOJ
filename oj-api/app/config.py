import os

DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://oj:oj_password@localhost:3306/oj")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
JWT_SECRET = os.getenv("JWT_SECRET", "development-secret")
JWT_EXPIRE_SECONDS = int(os.getenv("JWT_EXPIRE_SECONDS", "86400"))
QUEUE_NAME = "oj_submissions"
