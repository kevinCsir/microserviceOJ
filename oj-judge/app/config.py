import os

DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://oj:oj_password@localhost:3306/oj")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
QUEUE_NAME = "oj_submissions"
JUDGE_IMAGE = os.getenv("JUDGE_IMAGE", "gcc:14")
