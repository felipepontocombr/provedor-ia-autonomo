import time, os, uuid
from concurrent.futures import ThreadPoolExecutor
import httpx, pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update, create_engine, text
from sqlalchemy.engine import make_url
from app.config import Settings
from app.db import Base, Tenant, User, Credential, Inference
from app.main import create_app
from app.providers import Provider
from app.migrate import upgrade

@pytest.fixture
def setup(tmp_path):
    url = f'sqlite:///{tmp_path}/test.db'
    if os.environ.get('IA_TEST_POSTGRES_URL'):
        base = os.environ['IA_TEST_POSTGRES_URL']
        schema = 'test_' + uuid.uuid4().hex
        engine = create_engine(base)
        with engine.begin() as db: db.execute(text('CREATE SCHEMA ' + schema))
        engine.dispose()
        url = make_url(base).update_query_dict({'options': '-csearch_path=' + schema}).render_as_string(hide_password=False)
    s = Settings(database_url=url, provider_mode='mock', requests_per_minute=100)
    app = create_app(s)
    upgrade(s.database_url)
    with TestClient(app) as client: yield client, app, s

def account(client, app, email='one@example.test', balance=100000, tokens=100000):
    password = 'StrongTestPassword42!'
    assert client.post('/auth/register', json={'email': email, 'password': password}).status_code == 201
    r = client.post('/auth/login', json={'email': email, 'password': password})
    session = {'Authorization': 'Bearer '+r.json()['access_token']}
    key = client.post('/account/keys', headers=session, json={}).json()
    headers = {'Authorization': 'Bearer '+key['key']}
    with app.state.Session.begin() as db:
        user = db.scalar(select(User).where(User.email == email))
        db.execute(update(Tenant).where(Tenant.id == user.tenant_id).values(balance=balance, token_balance=tokens))
    return headers, session, key

def chat(client, headers, idem='request-0001', **kwargs):
    body = {'model': 'chat-basic', 'messages': [{'role': 'user', 'content': 'Olá'}], 'max_tokens': 32}
    body.update(kwargs)
    return client.post('/v1/chat/completions', headers={**headers, 'Idempotency-Key': idem}, json=body)

def test_health_and_unauthorized(setup):
    c,a,s = setup
    assert c.get('/health/live').status_code == 200
    assert c.get('/health/ready').json()['simulated'] is True
    assert c.get('/account/usage').status_code == 401
    assert c.get('/v1/models', headers={'Authorization': 'Bearer wrong'}).status_code == 401

def test_authentication_hashes_and_logout(setup):
    c,a,s=setup; h,session,k=account(c,a)
    with a.state.Session() as db:
        assert db.scalar(select(User)).password.startswith('$argon2id$')
        assert k['key'] not in [x.digest for x in db.scalars(select(Credential))]
    assert c.post('/auth/login', json={'email':'one@example.test','password':'incorrectpassword'}).status_code == 401
    assert c.post('/account/keys',headers=h,json={}).status_code == 403
    assert c.post('/auth/logout', headers=session).status_code == 204
    assert c.get('/account/keys',headers=session).status_code == 401

def test_balance_and_idempotency(setup):
    c,a,s=setup; h,_,_=account(c,a)
    r=chat(c,h); assert r.status_code == 200; assert r.json()['simulated'] is True
    assert c.get('/account/usage',headers=h).json()['balance_microbrl'] == 90000
    assert chat(c,h).status_code == 409
    assert c.get('/account/usage',headers=h).json()['balance_microbrl'] == 90000
    assert len(c.get('/account/requests',headers=h).json()) == 1
    assert chat(c,h,max_tokens=64).status_code == 409

def test_insufficient_balance_and_tokens(setup):
    c,a,s=setup; h,_,_=account(c,a,balance=9999)
    assert chat(c,h).status_code == 402
    h,_,_=account(c,a,email='two@example.test',tokens=10)
    assert chat(c,h).status_code == 402
    assert c.get('/account/usage',headers=h).json()['balance_microbrl'] == 100000

def test_isolation_and_revocation(setup):
    c,a,s=setup; h,session,k=account(c,a); other,other_session,_=account(c,a,'two@example.test')
    assert c.delete('/account/keys/'+k['id'],headers=other_session).status_code == 404
    assert all(x['id'] != k['id'] for x in c.get('/account/keys',headers=other_session).json())
    chat(c,h)
    assert c.get('/account/requests',headers=other).json() == []
    assert c.delete('/account/keys/'+k['id'],headers=session).status_code == 204
    assert chat(c,h,idem='request-0002').status_code == 401

def test_validation_and_suspend(setup):
    c,a,s=setup; h,_,_=account(c,a)
    assert chat(c,h,model='unapproved').status_code == 404
    assert chat(c,h,stream=True).status_code == 422
    assert chat(c,h,max_tokens=513).status_code == 422
    assert chat(c,h,messages=[{'role':'user','content':'á'*5000}]).status_code == 422
    with a.state.Session.begin() as db: db.execute(update(Tenant).values(suspended=1))
    assert chat(c,h).status_code == 403

def test_rate_limit(setup):
    c,a,s=setup; s.requests_per_minute=1; h,_,_=account(c,a)
    assert chat(c,h).status_code == 200
    assert chat(c,h,idem='request-0002').status_code == 429

def test_concurrent_reservation_never_overdraws(setup):
    c,a,s=setup; h,_,_=account(c,a,balance=10000)
    with ThreadPoolExecutor(max_workers=8) as pool:
        codes=list(pool.map(lambda i:chat(c,h,idem=f'concurrent-{i:03}').status_code,range(8)))
    assert codes.count(200) == 1
    assert codes.count(402) == 7
    assert c.get('/account/usage',headers=h).json()['balance_microbrl'] == 0

def test_concurrent_duplicate_charged_once(setup):
    c,a,s=setup; h,_,_=account(c,a)
    with ThreadPoolExecutor(max_workers=4) as pool:
        codes=list(pool.map(lambda i:chat(c,h).status_code,range(4)))
    assert codes.count(200) == 1
    assert codes.count(409) == 3
    assert c.get('/account/usage',headers=h).json()['balance_microbrl'] == 90000

def test_provider_rejected_refunds(setup):
    c,a,s=setup; h,_,_=account(c,a)
    s.provider_mode='compatible'; s.provider_urls='https://upstream.test/v1'; s.provider_model='test'
    # App Provider lê o mesmo settings; troca transport sem rede externa.
    with httpx.MockTransport(lambda r:httpx.Response(401)) as transport:
        # Recriar app sobre o mesmo banco com transport controlado.
        app=create_app(s,Provider(s,transport)); client=TestClient(app)
        assert chat(client,h).status_code == 503
        assert client.get('/account/usage',headers=h).json()['balance_microbrl'] == 100000
        assert client.get('/account/requests',headers=h).json()[0]['status'] == 'rejected'

def test_timeout_keeps_reservation_no_retry(setup):
    c,a,s=setup; h,_,_=account(c,a); calls=[]
    s.provider_mode='compatible'; s.provider_urls='https://one.test/v1,https://two.test/v1'; s.provider_model='test'
    def timeout(r): calls.append(r); raise httpx.ReadTimeout('private upstream error')
    app=create_app(s,Provider(s,httpx.MockTransport(timeout))); client=TestClient(app)
    r=chat(client,h); assert r.status_code == 502; assert 'private' not in r.text
    assert len(calls) == 1
    assert client.get('/account/usage',headers=h).json()['balance_microbrl'] == 90000
    assert client.get('/account/requests',headers=h).json()[0]['status'] == 'uncertain'

def test_failover_only_on_explicit_rate_rejection(setup):
    c,a,s=setup; h,_,_=account(c,a); calls=[]
    s.provider_mode='compatible'; s.provider_urls='https://one.test/v1,https://two.test/v1'; s.provider_model='test'
    def handle(r):
        calls.append(r)
        if r.url.host == 'one.test': return httpx.Response(429)
        return httpx.Response(200,json={'choices':[{'message':{'content':'Response'}}], 'usage':{'prompt_tokens':5,'completion_tokens':3}})
    app=create_app(s,Provider(s,httpx.MockTransport(handle))); client=TestClient(app)
    assert chat(client,h).status_code == 200
    assert len(calls) == 2
    assert client.get('/account/usage',headers=h).json()['balance_microbrl'] == 90000

def test_production_fails_closed():
    with pytest.raises(ValueError): Settings(environment='production',database_url='sqlite:///bad.db')
    with pytest.raises(ValueError): Settings(environment='production',database_url='postgresql+psycopg://localhost/test',provider_mode='mock')

def test_disabled_provider_no_charge(tmp_path):
    app=create_app(Settings(database_url=f'sqlite:///{tmp_path}/d.db'))
    upgrade(app.state.settings.database_url)
    c=TestClient(app); h,_,_=account(c,app)
    assert c.get('/health/ready').status_code == 503
    assert chat(c,h).status_code == 503
    assert c.get('/account/usage',headers=h).json()['balance_microbrl'] == 100000

def test_chunked_body_limit(setup):
    c,a,s=setup
    r=c.post('/auth/login',content=iter([b'a'*20000,b'b'*20000]),headers={'Content-Type':'application/json'})
    assert r.status_code == 413

def test_login_rate_limit_and_expired_session(setup):
    c,a,s=setup; h,session,k=account(c,a)
    with a.state.Session.begin() as db:
        db.execute(update(Credential).where(Credential.kind == 'session').values(expires=1))
    assert c.get('/account/keys',headers=session).status_code == 401
    for _ in range(18):
        assert c.post('/auth/login',json={'email':'missing@example.test','password':'incorrectpassword'}).status_code == 401
    assert c.post('/auth/login',json={'email':'missing@example.test','password':'incorrectpassword'}).status_code == 429

def test_missing_upstream_usage_keeps_reservation(setup):
    c,a,s=setup; h,_,_=account(c,a)
    s.provider_mode='compatible'; s.provider_urls='https://one.test/v1'; s.provider_model='test'
    transport=httpx.MockTransport(lambda r:httpx.Response(200,json={'choices':[{'message':{'content':'answer'}}]}))
    client=TestClient(create_app(s,Provider(s,transport)))
    assert chat(client,h).status_code == 502
    assert client.get('/account/usage',headers=h).json()['balance_microbrl'] == 90000
