"""Teste HTTP local integrado. Mock explícito; sem fornecedor externo."""
import json, os, signal, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
ROOT = Path(__file__).resolve().parents[1]
def port():
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); return s.getsockname()[1]
def wait(url, process):
    deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        if process.poll() is not None: raise RuntimeError('Servidor encerrou antes da verificação')
        try:
            if httpx.get(url,timeout=1,trust_env=False).status_code == 200: return
        except httpx.HTTPError: pass
        time.sleep(.2)
    raise RuntimeError('Servidor não respondeu no prazo')
def main():
    evidence=[]; processes=[]
    def check(name, passed):
        assert passed, name
        evidence.append({'check':name,'passed':True})
    with tempfile.TemporaryDirectory(prefix='ia-smoke-') as tmp:
        bport,fport=port(),port()
        env={**os.environ,'IA_DATABASE_URL':'sqlite:///'+str(Path(tmp)/'test.db'),'IA_PROVIDER_MODE':'mock','IA_ENVIRONMENT':'development','FRONTEND_ORIGIN':f'http://127.0.0.1:{fport}','NEXT_TELEMETRY_DISABLED':'1','BACKEND_URL':f'http://127.0.0.1:{bport}'}
        backend=ROOT/'backend'; frontend=ROOT/'frontend'
        subprocess.run([sys.executable,'-m','app.manage','init-db'],cwd=backend,env=env,check=True,capture_output=True)
        with (Path(tmp)/'servers.log').open('w') as log:
            try:
                processes.append(subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(bport)],cwd=backend,env=env,stdout=log,stderr=log,start_new_session=True))
                wait(f'http://127.0.0.1:{bport}/health/live',processes[-1])
                processes.append(subprocess.Popen(['npm','run','dev','--','--port',str(fport)],cwd=frontend,env=env,stdout=log,stderr=log,start_new_session=True))
                origin=f'http://127.0.0.1:{fport}'; wait(origin,processes[-1])
                with httpx.Client(base_url=origin,headers={'Origin':origin},timeout=40,trust_env=False) as c:
                    r=c.get('/');check('frontend_home_http_200',r.status_code==200 and 'NEXO IA' in r.text)
                    prefix='/api/proxy/'
                    body={'email':'smoke@example.test','password':'SmokePassword42!'}
                    r=c.post(prefix+'auth/register',json=body);
                    if r.status_code != 201: print('Registration diagnostic:',r.status_code,r.text)
                    check('register_real_local_http',r.status_code==201)
                    r=c.post(prefix+'auth/login',json=body)
                    check('login_http_only_cookie',r.status_code==200 and 'HttpOnly' in r.headers.get('set-cookie','') and 'access_token' not in r.text)
                    check('new_account_zero_balance',c.get(prefix+'account/usage').json()['balance_microbrl']==0)
                    chat={'model':'chat-basic','messages':[{'role':'user','content':'Teste HTTP local'}],'max_tokens':32}
                    check('zero_balance_blocks_chat',c.post(prefix+'v1/chat/completions',json=chat,headers={'Idempotency-Key':'smoke-block-01'}).status_code==402)
                    subprocess.run([sys.executable,'-m','app.manage','credit','--email',body['email'],'--microbrl','100000','--tokens','100000','--reason','local_test_only'],cwd=backend,env=env,check=True,capture_output=True)
                    r=c.post(prefix+'v1/chat/completions',json=chat,headers={'Idempotency-Key':'smoke-success-01'})
                    check('chat_simulated_over_real_http',r.status_code==200 and r.json()['simulated'] is True)
                    check('balance_debited_exactly_once',c.get(prefix+'account/usage').json()['balance_microbrl']==90000)
                    check('idempotency_through_frontend',c.post(prefix+'v1/chat/completions',json=chat,headers={'Idempotency-Key':'smoke-success-01'}).status_code==409)
                    check('request_history_through_frontend',len(c.get(prefix+'account/requests').json())==1)
                    k=c.post(prefix+'account/keys',json={}).json()
                    check('api_key_created',k['key'].startswith('ia_'))
                    check('api_key_revoked',c.delete(prefix+'account/keys/'+k['id']).status_code==204)
                    check('proxy_route_allowlist',c.get(prefix+'admin/credit').status_code==404)
                    with httpx.Client(base_url=origin,timeout=5,trust_env=False) as attacker:
                        check('csrf_missing_origin_rejected',attacker.post(prefix+'auth/login',json=body).status_code==403)
                    check('logout',c.post(prefix+'auth/logout',json={}).status_code==204)
                    check('logged_out_session_rejected',c.get(prefix+'account/usage').status_code==401)
            finally:
                for process in reversed(processes):
                    if process.poll() is None:
                        os.killpg(process.pid,signal.SIGTERM)
                        try: process.wait(timeout=5)
                        except subprocess.TimeoutExpired: os.killpg(process.pid,signal.SIGKILL); process.wait()
    result={'mode':'local_http_with_mock_inference','external_inference_executed':False,'checks':evidence,'passed':len(evidence),'timestamp_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    (ROOT/'docs'/'smoke-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
