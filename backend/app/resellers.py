import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update, func
from .db import Tenant, Credential, Subaccount, Reseller, Inference, RequestFunding, Ledger
from .security import new_token, digest

class ChildInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    label: str=Field(min_length=1,max_length=80)
    allowance_microbrl: int=Field(ge=0,le=10**12,strict=True)
    token_allowance: int=Field(ge=0,le=10**12,strict=True)
class ChildUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    suspended: bool | None=None
    allowance_microbrl: int | None=Field(default=None,ge=0,le=10**12,strict=True)
    token_allowance: int | None=Field(default=None,ge=0,le=10**12,strict=True)

def router(Session,session_auth):
    api=APIRouter(prefix='/reseller',tags=['revendedores'])
    def reseller_auth(c=Depends(session_auth)):
        with Session() as db:
            role=db.get(Reseller,c.tenant_id)
            if not role or not role.enabled:raise HTTPException(403,'Permissão de revendedor necessária')
        return c
    def owned(db,child_id,reseller_id):
        child=db.get(Subaccount,child_id)
        if not child or child.reseller_id!=reseller_id:raise HTTPException(404,'Subconta não encontrada')
        return child
    @api.get('/subaccounts')
    def children(c=Depends(reseller_auth)):
        with Session() as db:
            rows=db.execute(select(Subaccount,Tenant).join(Tenant,Tenant.id==Subaccount.tenant_id).where(Subaccount.reseller_id==c.tenant_id).limit(1000))
            return [{'id':child.tenant_id,'label':child.label,'suspended':bool(t.suspended),'allowance_microbrl':t.balance,'token_allowance':t.token_balance} for child,t in rows]
    @api.post('/subaccounts',status_code=201)
    def create_child(body:ChildInput,c=Depends(reseller_auth)):
        token=new_token('api')
        with Session.begin() as db:
            locked=db.execute(update(Tenant).where(Tenant.id==c.tenant_id,Tenant.suspended==0).values(count=Tenant.count))
            if locked.rowcount!=1:raise HTTPException(403,'Carteira suspensa')
            # Limite operacional para impedir criação irrestrita de recursos.
            if db.scalar(select(func.count()).select_from(Subaccount).where(Subaccount.reseller_id==c.tenant_id))>=1000:
                raise HTTPException(409,'Limite operacional de subcontas atingido')
            tenant=Tenant(balance=body.allowance_microbrl,token_balance=body.token_allowance);db.add(tenant);db.flush()
            db.add(Subaccount(tenant_id=tenant.id,reseller_id=c.tenant_id,label=body.label,created=int(time.time())))
            db.add(Credential(tenant_id=tenant.id,digest=digest(token),kind='api',label='Subconta API'))
            db.add(Ledger(tenant_id=tenant.id,amount=body.allowance_microbrl,reason='allowance_initial',created=int(time.time())))
            child_id=tenant.id
        return {'id':child_id,'key':token,'message':'Chave exibida uma vez. Limite autorizado não representa pagamento recebido.'}
    @api.patch('/subaccounts/{child_id}')
    def change(child_id:str,body:ChildUpdate,c=Depends(reseller_auth)):
        with Session.begin() as db:
            owned(db,child_id,c.tenant_id)
            changes={}
            if body.suspended is not None:changes['suspended']=int(body.suspended)
            if body.allowance_microbrl is not None:changes['balance']=body.allowance_microbrl
            if body.token_allowance is not None:changes['token_balance']=body.token_allowance
            if not changes:raise HTTPException(422,'Nenhuma alteração informada')
            db.execute(update(Tenant).where(Tenant.id==child_id).values(count=Tenant.count))
            current=db.get(Tenant,child_id)
            delta=changes.get('balance',current.balance)-current.balance
            reason='reseller_change:'+c.id+':tokens='+str(changes.get('token_balance',current.token_balance))+':suspended='+str(changes.get('suspended',current.suspended))
            db.execute(update(Tenant).where(Tenant.id==child_id).values(**changes))
            db.add(Ledger(tenant_id=child_id,amount=delta,reason=reason,created=int(time.time())))
        return {'message':'Subconta atualizada'}
    @api.post('/subaccounts/{child_id}/keys',status_code=201)
    def rotate(child_id:str,c=Depends(reseller_auth)):
        token=new_token('api')
        with Session.begin() as db:
            owned(db,child_id,c.tenant_id)
            db.execute(update(Credential).where(Credential.tenant_id==child_id,Credential.kind=='api').values(revoked=1))
            db.add(Credential(tenant_id=child_id,digest=digest(token),kind='api',label='Subconta API'))
        return {'key':token,'message':'Chaves anteriores revogadas; copie a nova agora.'}
    @api.get('/report')
    def report(c=Depends(reseller_auth)):
        with Session() as db:
            rows=db.execute(select(Inference.tenant_id,func.count(),func.sum(Inference.reserved),func.sum(RequestFunding.wallet_reserved)).join(RequestFunding,RequestFunding.request_id==Inference.id).where(RequestFunding.wallet_id==c.tenant_id,Inference.tenant_id!=c.tenant_id,Inference.status.in_(['completed','reconciled_charged'])).group_by(Inference.tenant_id))
            return {'accounts':[{'subaccount_id':tid,'completed_requests':count,'retail_microbrl':retail,'wallet_debit_microbrl':wholesale,'projected_margin_microbrl':retail-wholesale} for tid,count,retail,wholesale in rows],
                    'payments_received_verified':False,'upstream_cost_verified':False}
    return api
