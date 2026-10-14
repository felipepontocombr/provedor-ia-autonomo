"""Conciliação local de operador, com evidência externa e efeito financeiro único."""
import re, time
from sqlalchemy import select, update
from .db import Inference, Tenant, Ledger, Reconciliation, RequestFunding
from . import budgets

class ReconciliationError(ValueError): pass
class ReconciliationConflict(ReconciliationError): pass

def reconcile(Session, request_id, decision, actor, evidence_sha256, tokens_used=0, now=None):
    now = int(time.time()) if now is None else now
    if decision not in {'refund','charge'}: raise ReconciliationError('Decisão inválida')
    if not re.fullmatch(r'[A-Za-z0-9_.-]{3,80}', actor): raise ReconciliationError('Identificador do operador inválido')
    if not re.fullmatch(r'[a-f0-9]{64}', evidence_sha256): raise ReconciliationError('Exige SHA-256 de evidência externa; não informe segredos')
    if type(tokens_used) is not int or tokens_used < 0: raise ReconciliationError('Uso de tokens inválido')
    if decision == 'refund' and tokens_used != 0: raise ReconciliationError('Devolução exige confirmação de ausência de consumo')
    with Session.begin() as db:
        r = db.get(Inference, request_id)
        if not r: raise ReconciliationError('Solicitação não encontrada')
        prior=db.scalar(select(Reconciliation).where(Reconciliation.request_id==request_id))
        if prior:
            signature=(prior.decision,prior.actor,prior.evidence_sha256,prior.tokens_used)
            if signature != (decision,actor,evidence_sha256,tokens_used):
                raise ReconciliationConflict('Conciliação já registrada com decisão ou evidência diferente')
            return {'request_id':request_id,'status':r.status,'duplicate':True}
        if r.status not in {'pending','uncertain'}: raise ReconciliationConflict('Estado não conciliável')
        if r.status == 'pending' and now-r.created < 3600:
            raise ReconciliationConflict('Solicitação recente pode estar em execução; não alterada')
        if tokens_used > r.tokens_reserved:
            raise ReconciliationError('Uso acima da reserva exige investigação; reserva não alterada')
        target='reconciled_refunded' if decision=='refund' else 'reconciled_charged'
        result=db.execute(update(Inference).where(Inference.id==r.id,Inference.status==r.status).values(status=target,tokens_used=tokens_used))
        if result.rowcount != 1: raise ReconciliationConflict('Estado alterado por outro processo; consulte novamente')
        refund=r.reserved if decision=='refund' else 0
        budgets.release(db,r,tokens_used,decision=='refund')
        funding=db.get(RequestFunding,r.id)
        if refund and funding and funding.wallet_id!=r.tenant_id:
            db.add(Ledger(tenant_id=funding.wallet_id,amount=funding.wallet_reserved,reason='reconcile_wallet:'+r.id,created=now))
        db.add(Ledger(tenant_id=r.tenant_id,amount=refund,reason='reconcile:'+r.id+':'+decision,created=now))
        db.add(Reconciliation(request_id=r.id,tenant_id=r.tenant_id,decision=decision,tokens_used=tokens_used,refunded=refund,actor=actor,evidence_sha256=evidence_sha256,created=now))
    return {'request_id':request_id,'status':target,'duplicate':False}

def pending(Session, minimum_age=3600, now=None):
    if minimum_age < 3600: raise ReconciliationError('Idade mínima permitida: 3600 segundos')
    now=int(time.time()) if now is None else now
    with Session() as db:
        return [{'request_id':r.id,'tenant_id':r.tenant_id,'status':r.status,'age_seconds':now-r.created,'reserved_microbrl':r.reserved,'tokens_reserved':r.tokens_reserved}
                for r in db.scalars(select(Inference).where(Inference.status.in_(['pending','uncertain']),Inference.created<=now-minimum_age).order_by(Inference.created).limit(100))]
