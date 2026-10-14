import hashlib, secrets
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
passwords = PasswordHasher()
def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def new_token(kind): return ('ia_' if kind == 'api' else 'ses_') + secrets.token_urlsafe(32)
def verify(encoded, password):
    try: return passwords.verify(encoded, password)
    except (VerificationError, InvalidHashError): return False
