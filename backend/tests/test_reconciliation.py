import time
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from app.db import Tenant, Inference, Ledger, Reconciliation
from app.reconciliation import reconcile, pending, ReconciliationError, ReconciliationConflict
from test_gateway import setup, account, chat

EVIDENCE = 'a'*64

def unresolved(c,a,h,age=7200,status='uncertain'):
    assert chat(c,h).status_code==200
    with a.state.Session.begin() as db:
        r=db.scalar(select(Inference));r.status=status;r.created=int(time.time())-age
        # Representa uma reserva ainda inteira, anterior à conciliação.
        t=db.get(Tenant,r.tenant_id);t.token_balance=100000-r.tokens_reserved
        return r.id, r.tokens_reserved

def test_refund_once_with_audit(setup):
    c,a,s=setup;h,_,_=account(c,a);rid,reserved=unresolved(c,a,h)
    result=reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)
    assert result['status']=='reconciled_refunded' and not result['duplicate']
    assert reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)['duplicate']
    with a.state.Session() as db:
        t=db.scalar(select(Tenant));assert t.balance==100000 and t.token_balance==100000
        audit=db.scalar(select(Reconciliation));assert audit.refunded==10000 and audit.evidence_sha256==EVIDENCE
        assert db.scalar(select(func.count()).select_from(Reconciliation))==1
        assert db.scalar(select(func.count()).select_from(Ledger).where(Ledger.reason.like('reconcile:%')))==1

def test_charge_releases_unused_tokens_only(setup):
    c,a,s=setup;h,_,_=account(c,a);rid,reserved=unresolved(c,a,h)
    reconcile(a.state.Session,rid,'charge','operator.local',EVIDENCE,tokens_used=25)
    with a.state.Session() as db:
        t=db.scalar(select(Tenant));assert t.balance==90000 and t.token_balance==99975
        assert db.get(Inference,rid).tokens_used==25
    with pytest.raises(ReconciliationConflict):reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)
    with pytest.raises(ReconciliationConflict):reconcile(a.state.Session,rid,'charge','other.operator',EVIDENCE,25)

def test_pending_age_guard_and_listing(setup):
    c,a,s=setup;h,_,_=account(c,a);rid,_=unresolved(c,a,h,age=30,status='pending')
    with pytest.raises(ReconciliationConflict):reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)
    assert pending(a.state.Session)==[]
    with a.state.Session.begin() as db:db.execute(update(Inference).values(created=int(time.time())-7200))
    assert pending(a.state.Session)[0]['request_id']==rid
    assert reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)['status']=='reconciled_refunded'

def test_invalid_evidence_and_bounds_keep_reservation(setup):
    c,a,s=setup;h,_,_=account(c,a);rid,reserved=unresolved(c,a,h)
    for actor,evidence,tokens,decision in [('x',EVIDENCE,0,'refund'),('operator','secret',0,'refund'),('operator',EVIDENCE,-1,'charge'),('operator',EVIDENCE,reserved+1,'charge'),('operator',EVIDENCE,1,'refund')]:
        with pytest.raises(ReconciliationError):reconcile(a.state.Session,rid,decision,actor,evidence,tokens)
    with a.state.Session() as db:
        assert db.scalar(select(Tenant)).balance==90000
        assert db.scalar(select(func.count()).select_from(Reconciliation))==0
        assert db.get(Inference,rid).status=='uncertain'

def test_completed_request_cannot_be_refunded(setup):
    c,a,s=setup;h,_,_=account(c,a);chat(c,h)
    with a.state.Session() as db:rid=db.scalar(select(Inference.id))
    with pytest.raises(ReconciliationConflict):reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)

def test_concurrent_refund_applies_once(setup):
    c,a,s=setup;h,_,_=account(c,a);rid,_=unresolved(c,a,h)
    def attempt(i):
        try:return reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)
        except ReconciliationConflict:return {'conflict':True}
    with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(attempt,range(8)))
    assert sum(not r.get('duplicate') and not r.get('conflict') for r in results)==1
    with a.state.Session() as db:
        t=db.scalar(select(Tenant));assert t.balance==100000 and t.token_balance==100000
        assert db.scalar(select(func.count()).select_from(Reconciliation))==1

def test_financial_and_audit_rollback_together(setup):
    c,a,s=setup;h,_,_=account(c,a);rid,_=unresolved(c,a,h)
    from sqlalchemy import event
    def fail(mapper,connection,target):raise RuntimeError('simulated audit failure')
    event.listen(Reconciliation,'before_insert',fail)
    try:
        with pytest.raises(RuntimeError):reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)
    finally:event.remove(Reconciliation,'before_insert',fail)
    with a.state.Session() as db:
        assert db.scalar(select(Tenant)).balance==90000
        assert db.get(Inference,rid).status=='uncertain'
        assert db.scalar(select(func.count()).select_from(Reconciliation))==0

def test_foreign_keys_enforced(setup):
    c,a,s=setup
    with pytest.raises(IntegrityError):
        with a.state.Session.begin() as db:
            db.add(Ledger(tenant_id='nonexistent',amount=10,reason='invalid',created=1))

@pytest.mark.parametrize('outcome',['complete','reject','uncertain'])
def test_late_upstream_cannot_overwrite_operator_reconciliation(setup,outcome):
    from app.main import create_app
    from app.providers import ProviderUnavailable, ProviderUncertain
    from fastapi.testclient import TestClient
    c,a,s=setup;h,_,_=account(c,a)
    class LateProvider:
        async def complete(self,messages,max_tokens):
            with a.state.Session.begin() as db:
                r=db.scalar(select(Inference));r.created=int(time.time())-7200;rid=r.id
            reconcile(a.state.Session,rid,'refund','operator.local',EVIDENCE)
            if outcome=='reject': raise ProviderUnavailable()
            if outcome=='uncertain': raise ProviderUncertain()
            return {'prompt_tokens':3,'completion_tokens':2,'content':'Late answer','simulated':True}
    with TestClient(create_app(s,LateProvider())) as client:
        assert chat(client,h).status_code==409
    with a.state.Session() as db:
        t=db.scalar(select(Tenant));assert t.balance==100000 and t.token_balance==100000
        assert db.scalar(select(Inference)).status=='reconciled_refunded'
        assert db.scalar(select(func.count()).select_from(Reconciliation))==1
