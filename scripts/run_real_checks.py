"""Run owned-temporary-record checks on the configured application databases."""
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.config import DATABASE_URL,MONGO_URI,MONGO_DATABASE
from app.database import engine

if __name__=='__main__':
    if engine.dialect.name not in {'mysql','mariadb'} or not MONGO_URI:
        raise SystemExit('Run this inside the configured Docker app with both databases connected.')
    environment=os.environ.copy()
    environment.update(RUN_STOCK_PLANNING_INTEGRATION='1',STOCK_CHECK_DATABASE_URL=DATABASE_URL,
        STOCK_CHECK_DATABASE=engine.url.database,STOCK_CHECK_MONGO_URI=MONGO_URI,STOCK_CHECK_MONGO_DATABASE=MONGO_DATABASE,
        PYTHONDONTWRITEBYTECODE='1')
    raise SystemExit(subprocess.run([sys.executable,'-m','pytest','-q','-p','no:cacheprovider',
        'tests/integration/test_stock_planning_real.py'],env=environment).returncode)
