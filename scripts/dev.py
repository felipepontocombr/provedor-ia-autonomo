"""Inicializa apenas banco local do projeto e inicia os dois servidores."""
import argparse, os, signal, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--simulate',action='store_true');args=p.parse_args()
env={**os.environ,'IA_ENVIRONMENT':'development','IA_DATABASE_URL':'sqlite:///'+str(ROOT/'backend'/'development.db'),'IA_PROVIDER_MODE':'mock' if args.simulate else os.environ.get('IA_PROVIDER_MODE','disabled'),'FRONTEND_ORIGIN':'http://127.0.0.1:3000','BACKEND_URL':'http://127.0.0.1:8000','NEXT_TELEMETRY_DISABLED':'1'}
subprocess.run([sys.executable,'-m','app.manage','init-db'],cwd=ROOT/'backend',env=env,check=True)
processes=[]
try:
    processes.append(subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000'],cwd=ROOT/'backend',env=env))
    processes.append(subprocess.Popen(['npm.cmd' if os.name=='nt' else 'npm','run','dev'],cwd=ROOT/'frontend',env=env))
    print('Frontend: http://127.0.0.1:3000 | API: http://127.0.0.1:8000/docs',flush=True)
    processes[-1].wait()
except KeyboardInterrupt: pass
finally:
    for process in processes:
        if process.poll() is None: process.terminate()
    for process in processes:
        try: process.wait(timeout=5)
        except subprocess.TimeoutExpired: process.kill();process.wait()
