from concurrent.futures import ThreadPoolExecutor
import time
import httpx, pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update, func
from app.db import Tenant, Reseller, Subaccount, Inference, RequestFunding, Ledger, User
from app.main import create_app
from app.providers import Provider
from app.reconciliation import reconcile
from test_gateway import setup, account, chat

def reseller(c,a,email='owner@example.test',balance=100000,tokens=100000,markup=2000):
    h,session,key=account(c,a,email,balance,tokens)
    with a.state.Session.begin() as db:
        tid=db.scalar(select(User.tenant_id).where(User.email==email))
        db.add(Reseller(tenant_id=tid,markup_bps=markup,enabled=1))
    return h,session,tid

def child(c,session,allowance=100000,tokens=100000,label='Child'):
    r=c.post('/reseller/subaccounts',headers=session,json={'label':label,'allowance_microbrl':allowance,'token_allowance':tokens})
    assert r.status_code==201,r.text
    data=r.json();return {'Authorization':'Bearer '+data['key']},data['id']

def test_customer_api_key_and_child_cannot_manage_reseller(setup):
    c,a,s=setup;customer,session,_=account(c,a)
    assert c.get('/reseller/subaccounts',headers=session).status_code==403
    h,owner,tid=reseller(c,a)
    assert c.get('/reseller/subaccounts',headers=h).status_code==403
    ch,cid=child(c,owner)
    assert c.get('/reseller/subaccounts',headers=ch).status_code==403
    assert c.post('/account/keys',headers=ch,json={}).status_code==403
    assert c.post('/auth/register',json={'email':'x@example.test','password':'LongPassword42!','role':'reseller'}).status_code==422

def test_child_creation_does_not_mint_wallet_balance(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a,balance=0)
    ch,cid=child(c,owner,allowance=999999)
    assert chat(c,ch).status_code==402
    with a.state.Session() as db:
        assert db.get(Tenant,tid).balance==0
        assert db.get(Tenant,cid).balance==999999
        assert db.scalar(select(func.count()).select_from(Inference))==0

def test_markup_wallet_debit_and_reports(setup):
    c,a,s=setup;h,owner,tid=reseller(c,a);ch,cid=child(c,owner)
    assert c.get('/account/usage',headers=ch).json()['price_per_request_microbrl']==12000
    assert c.get('/account/usage',headers=ch).json()['balance_kind']=='spending_allowance'
    assert chat(c,ch).status_code==200
    with a.state.Session() as db:
        assert db.get(Tenant,tid).balance==90000
        assert db.get(Tenant,cid).balance==88000
        funding=db.scalar(select(RequestFunding));assert funding.wallet_id==tid and funding.wallet_reserved==10000
        assert db.get(Tenant,tid).token_balance==db.get(Tenant,cid).token_balance
    report=c.get('/reseller/report',headers=owner).json()
    assert report['accounts'][0]['projected_margin_microbrl']==2000
    assert report['payments_received_verified'] is False
    assert c.get('/account/requests',headers=h).json()==[]

def test_cannot_access_or_change_other_resellers_children(setup):
    c,a,s=setup;_,one,_=reseller(c,a);_,two,_=reseller(c,a,'other@example.test')
    ch,cid=child(c,one)
    assert c.get('/reseller/subaccounts',headers=two).json()==[]
    assert c.patch('/reseller/subaccounts/'+cid,headers=two,json={'suspended':True}).status_code==404
    assert c.post('/reseller/subaccounts/'+cid+'/keys',headers=two).status_code==404
    assert c.get('/reseller/report',headers=two).json()['accounts']==[]

def test_child_allowance_blocks_without_debiting_shared_wallet(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a);ch,cid=child(c,owner,allowance=11999)
    assert chat(c,ch).status_code==402
    with a.state.Session() as db:
        assert db.get(Tenant,tid).balance==100000
        assert db.get(Tenant,cid).balance==11999

def test_shared_wallet_concurrent_requests_never_overdraw(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a,balance=10000)
    children=[child(c,owner) for _ in range(4)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        codes=list(pool.map(lambda i:chat(c,children[i][0],idem=f'shared-{i:03}').status_code,range(4)))
    assert codes.count(200)==1 and codes.count(402)==3
    with a.state.Session() as db:
        assert db.get(Tenant,tid).balance==0
        assert sum(db.get(Tenant,cid).balance for _,cid in children)==400000-12000

def test_shared_wallet_global_rate_limit(setup):
    c,a,s=setup;s.requests_per_minute=1;_,owner,tid=reseller(c,a)
    one,_=child(c,owner);two,cid=child(c,owner)
    assert chat(c,one).status_code==200
    assert chat(c,two).status_code==429
    with a.state.Session() as db:assert db.get(Tenant,cid).balance==100000

def test_parent_suspension_disable_and_key_rotation(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a);ch,cid=child(c,owner)
    with a.state.Session.begin() as db:db.execute(update(Tenant).where(Tenant.id==tid).values(suspended=1))
    assert chat(c,ch).status_code==403
    with a.state.Session.begin() as db:db.execute(update(Tenant).where(Tenant.id==tid).values(suspended=0))
    new=c.post('/reseller/subaccounts/'+cid+'/keys',headers=owner).json()['key']
    assert chat(c,ch).status_code==401
    ch={'Authorization':'Bearer '+new}
    assert c.patch('/reseller/subaccounts/'+cid,headers=owner,json={'suspended':True}).status_code==200
    assert chat(c,ch).status_code==403
    assert c.patch('/reseller/subaccounts/'+cid,headers=owner,json={'suspended':False}).status_code==200
    with a.state.Session.begin() as db:db.execute(update(Reseller).where(Reseller.tenant_id==tid).values(enabled=0))
    assert chat(c,ch).status_code==403
    assert c.get('/reseller/report',headers=owner).status_code==403

def test_rejection_refunds_both_allowance_and_wallet(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a);ch,cid=child(c,owner)
    s.provider_mode='compatible';s.provider_urls='https://upstream.test/v1';s.provider_model='test'
    with TestClient(create_app(s,Provider(s,httpx.MockTransport(lambda r:httpx.Response(401))))) as client:
        assert chat(client,ch).status_code==503
    with a.state.Session() as db:
        assert db.get(Tenant,tid).balance==100000
        assert db.get(Tenant,cid).balance==100000
        assert db.get(Tenant,tid).token_balance==100000
        assert db.get(Tenant,cid).token_balance==100000

def test_uncertain_reconciliation_refunds_original_wallet_once(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a);ch,cid=child(c,owner)
    s.provider_mode='compatible';s.provider_urls='https://upstream.test/v1';s.provider_model='test'
    def timeout(r):raise httpx.ReadTimeout('test')
    with TestClient(create_app(s,Provider(s,httpx.MockTransport(timeout)))) as client:assert chat(client,ch).status_code==502
    with a.state.Session() as db:rid=db.scalar(select(Inference.id))
    reconcile(a.state.Session,rid,'refund','operator.local','b'*64)
    reconcile(a.state.Session,rid,'refund','operator.local','b'*64)
    with a.state.Session() as db:
        assert db.get(Tenant,tid).balance==100000
        assert db.get(Tenant,cid).balance==100000
        assert db.get(Tenant,tid).token_balance==100000

def test_subaccounts_are_not_globally_reused_idempotency(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a);one,one_id=child(c,owner);two,two_id=child(c,owner)
    assert chat(c,one).status_code==200 and chat(c,two).status_code==200
    assert len(c.get('/account/requests',headers=one).json())==1
    assert len(c.get('/account/requests',headers=two).json())==1
    with a.state.Session() as db:assert db.get(Tenant,tid).balance==80000

@pytest.mark.parametrize('parent_tokens,child_tokens',[ (10,100000),(100000,10)])
def test_token_shortage_rolls_back_all_wallets(setup,parent_tokens,child_tokens):
    c,a,s=setup;_,owner,tid=reseller(c,a,tokens=parent_tokens);ch,cid=child(c,owner,tokens=child_tokens)
    assert chat(c,ch).status_code==402
    with a.state.Session() as db:
        assert db.get(Tenant,tid).balance==100000
        assert db.get(Tenant,cid).balance==100000
        assert db.get(Tenant,tid).token_balance==parent_tokens
        assert db.get(Tenant,cid).token_balance==child_tokens

def test_allowance_change_is_scoped_and_audited(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a);ch,cid=child(c,owner)
    r=c.patch('/reseller/subaccounts/'+cid,headers=owner,json={'allowance_microbrl':50000,'token_allowance':20000})
    assert r.status_code==200
    with a.state.Session() as db:
        assert db.get(Tenant,cid).balance==50000
        assert db.get(Tenant,tid).balance==100000
        audit=db.scalar(select(Ledger).where(Ledger.reason.like('reseller_change:%')))
        assert audit.amount==-50000 and ':tokens=20000:' in audit.reason
    assert c.patch('/reseller/subaccounts/'+cid,headers=owner,json={'allowance_microbrl':-1}).status_code==422
    assert c.post('/reseller/subaccounts',headers=owner,json={'label':'Attempt','allowance_microbrl':1,'token_allowance':1,'reseller_id':'foreign'}).status_code==422

def test_price_change_does_not_change_original_refund(setup):
    c,a,s=setup;_,owner,tid=reseller(c,a);ch,cid=child(c,owner)
    s.provider_mode='compatible';s.provider_urls='https://upstream.test/v1';s.provider_model='test'
    def timeout(r):raise httpx.ReadTimeout('test')
    with TestClient(create_app(s,Provider(s,httpx.MockTransport(timeout)))) as client:assert chat(client,ch).status_code==502
    with a.state.Session.begin() as db:
        rid=db.scalar(select(Inference.id));db.get(Reseller,tid).markup_bps=4000
    reconcile(a.state.Session,rid,'refund','operator.local','c'*64)
    with a.state.Session() as db:
        assert db.get(Tenant,cid).balance==100000
        assert db.get(Tenant,tid).balance==100000
