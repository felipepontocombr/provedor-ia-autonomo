import hashlib, json, time
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, update, func, text
from sqlalchemy.exc import IntegrityError
from .config import Settings
from .db import Base, Tenant, User, Credential, Inference, Ledger, AuthWindow, Subaccount, Reseller, RequestFunding, database
from .security import passwords, digest, new_token, verify
from .middleware import BodyLimit
from .migrate import HEAD
from . import budgets
from .resellers import router as reseller_router
from .providers import Provider, ProviderUnavailable, ProviderUncertain

class AccountInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    email: str = Field(min_length=5, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str = Field(min_length=12, max_length=128)
class KeyInput(BaseModel):
    label: str = Field(default='Minha chave', max_length=80)
class Message(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: Literal['system', 'user', 'assistant']
    content: str = Field(min_length=1, max_length=8192)
class ChatInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    model: str = 'chat-basic'
    messages: list[Message] = Field(min_length=1, max_length=64)
    max_tokens: int = Field(default=128, ge=1, le=4096)
    stream: Literal[False] = False

def create_app(settings=None, provider=None):
    s = settings or Settings()
    engine, Session = database(s.database_url)
    @asynccontextmanager
    async def lifespan(app):
        yield
        engine.dispose()
    app = FastAPI(title='Provedor IA Autônomo', version='0.3.0', lifespan=lifespan)
    app.add_middleware(BodyLimit)
    app.state.settings, app.state.engine, app.state.Session = s, engine, Session
    upstream = provider or Provider(s)
    # Migrações explícitas: startup não altera banco.
    def auth(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401, 'Credencial necessária')
        with Session() as db:
            c = db.scalar(select(Credential).where(Credential.digest == digest(authorization[7:]), Credential.revoked == 0))
            if not c or (c.expires and c.expires < int(time.time())): raise HTTPException(401, 'Credencial inválida')
            tenant = db.get(Tenant, c.tenant_id)
            if not tenant or tenant.suspended: raise HTTPException(403, 'Conta suspensa')
            child=db.get(Subaccount,c.tenant_id)
            if child:
                parent=db.get(Tenant,child.reseller_id);role=db.get(Reseller,child.reseller_id)
                if not parent or parent.suspended or not role or not role.enabled: raise HTTPException(403,'Carteira ou revendedor suspenso')
            return c
    def session_auth(c=Depends(auth)):
        if c.kind != 'session': raise HTTPException(403, 'Login necessário')
        return c
    app.include_router(reseller_router(Session,session_auth))
    @app.middleware('http')
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        return response
    @app.get('/health/live')
    def live(): return {'status': 'ok'}
    @app.get('/health/ready')
    def ready():
        try:
            with Session() as db:
                db.execute(select(Tenant.id).limit(1))
                if db.scalar(text('SELECT version_num FROM alembic_version')) != HEAD:
                    raise ValueError('Schema não atualizado')
        except Exception: raise HTTPException(503, 'Banco não inicializado ou indisponível') from None
        if s.provider_mode == 'disabled': raise HTTPException(503, 'Fornecedor não configurado')
        return {'database': 'ok', 'provider_configured': True, 'provider_connectivity_verified': False, 'simulated': s.provider_mode == 'mock'}
    dummy_hash = passwords.hash('dummy-authentication-timing-only')
    def auth_rate(request: Request):
        identity = hashlib.sha256((request.client.host if request.client else 'local').encode()).hexdigest()
        window = int(time.time()) // 60
        with Session.begin() as db:
            if not db.get(AuthWindow, identity):
                try:
                    with db.begin_nested():
                        db.add(AuthWindow(id=identity, window=window, count=0)); db.flush()
                except IntegrityError: pass
            db.execute(update(AuthWindow).where(AuthWindow.id == identity, AuthWindow.window < window).values(window=window, count=0))
            result = db.execute(update(AuthWindow).where(AuthWindow.id == identity, AuthWindow.count < 20).values(count=AuthWindow.count+1))
            if not result.rowcount: raise HTTPException(429, 'Limite de autenticação; aguarde')
    @app.post('/auth/register', status_code=201, dependencies=[Depends(auth_rate)])
    def register(body: AccountInput):
        with Session.begin() as db:
            t = Tenant(); db.add(t); db.flush()
            db.add(User(tenant_id=t.id, email=body.email.strip().lower(), password=passwords.hash(body.password)))
            try: db.flush()
            except IntegrityError: raise HTTPException(409, 'Cadastro indisponível') from None
        return {'message': 'Conta criada sem créditos. Faça login.'}
    @app.post('/auth/login', dependencies=[Depends(auth_rate)])
    def login(body: AccountInput):
        with Session.begin() as db:
            u = db.scalar(select(User).where(User.email == body.email.strip().lower()))
            if not verify(u.password if u else dummy_hash, body.password) or not u: raise HTTPException(401, 'Login inválido')
            if db.get(Tenant, u.tenant_id).suspended: raise HTTPException(403, 'Conta suspensa')
            token = new_token('session')
            db.add(Credential(tenant_id=u.tenant_id, digest=digest(token), kind='session', expires=int(time.time()) + s.session_hours * 3600))
        return {'access_token': token, 'token_type': 'bearer', 'expires_in': s.session_hours * 3600}
    @app.post('/auth/logout', status_code=204)
    def logout(c=Depends(session_auth)):
        with Session.begin() as db: db.execute(update(Credential).where(Credential.id == c.id).values(revoked=1))
    @app.post('/account/keys', status_code=201)
    def create_key(body: KeyInput, c=Depends(session_auth)):
        token = new_token('api')
        with Session.begin() as db:
            key = Credential(tenant_id=c.tenant_id, digest=digest(token), kind='api', label=body.label)
            db.add(key); db.flush(); key_id = key.id
        return {'id': key_id, 'key': token, 'message': 'Copie agora. A chave não será exibida novamente.'}
    @app.get('/account/keys')
    def keys(c=Depends(session_auth)):
        with Session() as db:
            return [{'id': k.id, 'label': k.label, 'revoked': bool(k.revoked)} for k in db.scalars(select(Credential).where(Credential.tenant_id == c.tenant_id, Credential.kind == 'api'))]
    @app.delete('/account/keys/{key_id}', status_code=204)
    def revoke(key_id: str, c=Depends(session_auth)):
        with Session.begin() as db:
            result = db.execute(update(Credential).where(Credential.id == key_id, Credential.tenant_id == c.tenant_id, Credential.kind == 'api').values(revoked=1))
            if not result.rowcount: raise HTTPException(404, 'Chave não encontrada')
    @app.get('/account/usage')
    def usage(c=Depends(auth)):
        with Session() as db:
            t = db.get(Tenant, c.tenant_id)
            funding=budgets.plan(db,t.id,s.request_price_microbrl)
            reseller=db.get(Reseller,t.id)
            return {'tenant_id': t.id, 'balance_microbrl': t.balance, 'token_balance': t.token_balance, 'price_per_request_microbrl': funding.retail, 'currency': 'BRL', 'simulated': s.provider_mode == 'mock', 'role':'subaccount' if funding.wallet_id!=t.id else ('reseller' if reseller and reseller.enabled else 'customer'), 'balance_kind':'spending_allowance' if funding.wallet_id!=t.id else 'wallet'}
    @app.get('/account/requests')
    def history(c=Depends(auth)):
        with Session() as db:
            return [{'id': r.id, 'status': r.status, 'reserved_microbrl': r.reserved, 'tokens_used': r.tokens_used, 'latency_ms': r.latency_ms, 'created': r.created} for r in db.scalars(select(Inference).where(Inference.tenant_id == c.tenant_id).order_by(Inference.created.desc()).limit(100))]
    @app.get('/v1/models')
    def models(c=Depends(auth)): return {'object': 'list', 'data': [{'id': s.model_alias, 'object': 'model', 'owned_by': 'gateway'}]}
    @app.post('/v1/chat/completions')
    async def chat(body: ChatInput, c=Depends(auth), idempotency_key: str = Header(min_length=8, max_length=128)):
        if body.model != s.model_alias: raise HTTPException(404, 'Modelo não autorizado')
        if s.provider_mode == 'disabled': raise HTTPException(503, 'Fornecedor não configurado')
        messages = [m.model_dump() for m in body.messages]
        input_bytes = sum(len(m['content'].encode()) for m in messages)
        if input_bytes > s.max_input_bytes or body.max_tokens > s.max_output_tokens: raise HTTPException(422, 'Limite de tokens ou entrada excedido')
        # Cota conservadora: bytes UTF-8 + margem para envelope do modelo.
        reserve_tokens = input_bytes + 1024 + 128 * len(messages) + body.max_tokens
        fingerprint = hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True).encode()).hexdigest()
        now = int(time.time()); window = now // 60
        with Session.begin() as db:
            old = db.scalar(select(Inference).where(Inference.tenant_id == c.tenant_id, Inference.idem == idempotency_key))
            if old:
                if old.fingerprint != fingerprint: raise HTTPException(409, 'Idempotency-Key reutilizada com conteúdo diferente')
                # Não guarda prompt/resposta. Uma repetição nunca reexecuta inferência.
                raise HTTPException(409, {'request_id': old.id, 'status': old.status, 'message': 'Solicitação já registrada; não foi reenviada'})
            funding=budgets.plan(db,c.tenant_id,s.request_price_microbrl)
            budgets.reserve(db,c.tenant_id,funding,reserve_tokens,window,s.requests_per_minute)
            r = Inference(tenant_id=c.tenant_id, idem=idempotency_key, fingerprint=fingerprint, reserved=funding.retail, tokens_reserved=reserve_tokens, created=now)
            db.add(r)
            db.add(Ledger(tenant_id=c.tenant_id, amount=-funding.retail, reason='reservation', created=now))
            if funding.wallet_id!=c.tenant_id:
                db.add(Ledger(tenant_id=funding.wallet_id,amount=-funding.wholesale,reason='subaccount_reservation',created=now))
            try: db.flush()
            except IntegrityError: raise HTTPException(409, 'Solicitação já registrada') from None
            request_id = r.id
            db.add(RequestFunding(request_id=r.id,wallet_id=funding.wallet_id,wallet_reserved=funding.wholesale))
        started = time.monotonic()
        try:
            response = await upstream.complete(messages, body.max_tokens)
            used = response['prompt_tokens'] + response['completion_tokens']
            if used > reserve_tokens: raise ProviderUncertain()
        except ProviderUnavailable:
            with Session.begin() as db:
                transitioned=db.execute(update(Inference).where(Inference.id == request_id, Inference.status == 'pending').values(status='rejected'))
                if transitioned.rowcount != 1: raise HTTPException(409, 'Reserva já conciliada; consulte o histórico')
                saved=db.get(Inference,request_id)
                budgets.release(db,saved,0,True)
                db.add(Ledger(tenant_id=c.tenant_id, amount=saved.reserved, reason='rejected_refund', created=int(time.time())))
                if funding.wallet_id!=c.tenant_id:db.add(Ledger(tenant_id=funding.wallet_id,amount=funding.wholesale,reason='subaccount_rejected_refund',created=int(time.time())))
            raise HTTPException(503, 'Fornecedor rejeitou a solicitação; reserva liberada') from None
        except Exception:
            with Session.begin() as db:
                transitioned=db.execute(update(Inference).where(Inference.id == request_id, Inference.status == 'pending').values(status='uncertain'))
                if transitioned.rowcount != 1: raise HTTPException(409, 'Reserva já conciliada; consulte o histórico')
            raise HTTPException(502, {'request_id': request_id, 'message': 'Resultado incerto; reserva mantida para conciliação, sem reenvio automático'}) from None
        with Session.begin() as db:
            transitioned=db.execute(update(Inference).where(Inference.id == request_id, Inference.status == 'pending').values(status='completed', tokens_used=used, latency_ms=int((time.monotonic()-started)*1000)))
            if transitioned.rowcount != 1: raise HTTPException(409, 'Reserva já conciliada; consulte o histórico')
            budgets.release(db,db.get(Inference,request_id),used,False)
        return {'id': request_id, 'object': 'chat.completion', 'created': now, 'model': body.model,
            'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': response['content']}, 'finish_reason': 'stop'}],
            'usage': {'prompt_tokens': response['prompt_tokens'], 'completion_tokens': response['completion_tokens'], 'total_tokens': used}, 'simulated': response['simulated']}
    return app

app = create_app()
