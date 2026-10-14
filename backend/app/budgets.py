"""Orçamento próprio ou subconta + carteira do revendedor, sempre na mesma transação."""
from dataclasses import dataclass
from fastapi import HTTPException
from sqlalchemy import select, update, exists
from .db import Tenant, Subaccount, Reseller, RequestFunding

@dataclass(frozen=True)
class FundingPlan:
    wallet_id: str
    retail: int
    wholesale: int

def plan(db,tenant_id,base_price):
    child=db.get(Subaccount,tenant_id)
    if not child:return FundingPlan(tenant_id,base_price,base_price)
    reseller=db.get(Reseller,child.reseller_id)
    if not reseller or not reseller.enabled:raise HTTPException(403,'Revendedor desabilitado')
    return FundingPlan(child.reseller_id,(base_price*(10000+reseller.markup_bps)+9999)//10000,base_price)

def reserve_one(db,tenant_id,price,tokens,window,limit,require_reseller=False):
    db.execute(update(Tenant).where(Tenant.id==tenant_id,Tenant.window<window).values(window=window,count=0))
    conditions=[Tenant.id==tenant_id,Tenant.suspended==0,Tenant.balance>=price,Tenant.token_balance>=tokens,Tenant.count<limit]
    if require_reseller:
        conditions.append(exists(select(Reseller.tenant_id).where(Reseller.tenant_id==tenant_id,Reseller.enabled==1)))
    changed=db.execute(update(Tenant).where(*conditions).values(balance=Tenant.balance-price,token_balance=Tenant.token_balance-tokens,count=Tenant.count+1))
    if not changed.rowcount:
        t=db.get(Tenant,tenant_id)
        if not t or t.suspended:raise HTTPException(403,'Conta ou carteira suspensa')
        if require_reseller and not db.get(Reseller,tenant_id).enabled:raise HTTPException(403,'Revendedor desabilitado')
        if t.count>=limit:raise HTTPException(429,'Limite de requisições da conta ou carteira')
        raise HTTPException(402,'Saldo ou cota insuficiente na conta ou carteira')

def reserve(db,tenant_id,funding,tokens,window,limit):
    reserve_one(db,tenant_id,funding.retail,tokens,window,limit)
    if funding.wallet_id!=tenant_id:
        reserve_one(db,funding.wallet_id,funding.wholesale,tokens,window,limit,True)

def release(db,inference,used_tokens,refund):
    """Libera reserva; chamado só após transição de estado bem-sucedida."""
    db.execute(update(Tenant).where(Tenant.id==inference.tenant_id).values(
        balance=Tenant.balance+(inference.reserved if refund else 0),
        token_balance=Tenant.token_balance+inference.tokens_reserved-used_tokens))
    funding=db.get(RequestFunding,inference.id)
    if funding and funding.wallet_id!=inference.tenant_id:
        db.execute(update(Tenant).where(Tenant.id==funding.wallet_id).values(
            balance=Tenant.balance+(funding.wallet_reserved if refund else 0),
            token_balance=Tenant.token_balance+inference.tokens_reserved-used_tokens))
