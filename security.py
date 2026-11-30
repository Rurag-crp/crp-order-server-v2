from datetime import datetime,timedelta,timezone
from jose import jwt
from passlib.context import CryptContext
from .config import settings
pwd=CryptContext(schemes=['argon2'],deprecated='auto')
def hash_password(v:str)->str: return pwd.hash(v)
def verify_password(v:str,h:str)->bool:
    try: return pwd.verify(v,h)
    except Exception: return False
def make_token(employee_id:str,role:str)->str:
    now=datetime.now(timezone.utc)
    return jwt.encode({'sub':employee_id,'role':role,'iat':now,'exp':now+timedelta(minutes=settings.jwt_expire_minutes)},settings.jwt_secret,algorithm='HS256')
def decode_token(t:str): return jwt.decode(t,settings.jwt_secret,algorithms=['HS256'])
