"""PostgreSQL real isolado em diretório temporário; sem conta de sistema nova.
Ferramenta de teste Linux: pip install pgserver==0.1.4. Não é dependência de produção.
"""
import os, pwd, shutil, subprocess, sys, tempfile
from pathlib import Path
import pgserver
from sqlalchemy.engine import URL
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='ia-pgtest-') as tmp:
    root=Path(tmp); install=root/'pginstall'
    shutil.copytree(Path(pgserver.__file__).parent/'pginstall',install)
    preexec=None
    if os.geteuid()==0:
        user=pwd.getpwnam('nobody')
        os.chown(root,user.pw_uid,user.pw_gid)
        def drop_privileges():
            os.setgroups([]);os.setgid(user.pw_gid);os.setuid(user.pw_uid)
        preexec=drop_privileges
    def run(args):
        return subprocess.run([str(install/'bin'/args[0]),*args[1:]],cwd=root,preexec_fn=preexec,check=True,capture_output=True,text=True)
    data=root/'data'; socket=root/'socket';socket.mkdir()
    if os.geteuid()==0: os.chown(socket,user.pw_uid,user.pw_gid)
    run(['initdb','-D',str(data),'-U','testuser','-A','trust','--no-locale','--encoding=UTF8'])
    run(['pg_ctl','-D',str(data),'-l',str(root/'postgres.log'),'-o',f"-k {socket} -h ''",'-w','start'])
    try:
        url=URL.create('postgresql+psycopg',username='testuser',database='postgres',query={'host':str(socket)}).render_as_string(hide_password=False)
        result=subprocess.run([sys.executable,'-m','pytest','-q','--junitxml=../docs/postgres-test-results.xml'],cwd=ROOT/'backend',env={**os.environ,'IA_TEST_POSTGRES_URL':url},capture_output=True,text=True)
        (ROOT/'docs'/'postgres-tests.txt').write_text(result.stdout+result.stderr)
        print(result.stdout)
        if result.returncode: print(result.stderr)
    finally: run(['pg_ctl','-D',str(data),'-m','fast','-w','stop'])
    sys.exit(result.returncode)
