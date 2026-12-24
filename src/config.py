from pathlib import Path
from datetime import date

ROOT_DIR = Path(__file__).resolve().parent.parent

SHOP_DIR = ROOT_DIR / "shop"
RESULTS_DIR = ROOT_DIR / "results"

DB_PATH = SHOP_DIR / "shop.db"
SQL_PATH = SHOP_DIR / "shop.sql"

RULES_PATH = SHOP_DIR / "rules.md"
COURSES_PATH = SHOP_DIR / "courses.md"

TODAY = date(2026, 12, 15)
REFUND_DATE_THRESHOLD = date(2026, 12, 1)

REFUND_PROGRESS_THRESHOLD = 30
CERTIFICATE_PROGRESS_THRESHOLD = 80

MAX_AGENT_STEPS = 10