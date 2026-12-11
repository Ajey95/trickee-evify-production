"""Isolated founder demo: restore the packaged SQLite snapshot into disposable storage."""
import gzip,os,shutil
from pathlib import Path

def main():
    if os.environ.get('ENVIRONMENT')!='demo' or os.environ.get('DATABASE_URL')!='sqlite:////tmp/trickee-founder.sqlite':raise RuntimeError('Founder demo environment guard failed')
    target=Path('/tmp/trickee-founder.sqlite')
    if not target.exists():
        with gzip.open('/app/founder.sqlite.gz','rb') as src,target.open('wb') as dst:shutil.copyfileobj(src,dst,1024*1024)
    from app.database import SessionLocal
    from app.services.driver_demo import seed
    with SessionLocal() as db:seed(db,'Driver-Demo!1211')
    from scripts.serve import main as serve
    serve()

if __name__=='__main__':main()
