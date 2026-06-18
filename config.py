import os

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
    DATABASE = os.path.join(os.path.dirname(__file__), "spendly.db")

class DevelopmentConfig(Config):
    DEBUG = True

class ProductionConfig(Config):
    DEBUG = False

config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}

CATEGORIES = ["Food", "Bills", "Health", "Transport", "Shopping", "Entertainment", "Other"]
