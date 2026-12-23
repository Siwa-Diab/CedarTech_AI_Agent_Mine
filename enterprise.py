"""Local enterprise prototype: signed sessions, service adapters and incident state."""
import os, time, secrets, hashlib, hmac, json, base64, threading
from contextvars import ContextVar
from contextlib import closing
from database import get_connection
session_token=ContextVar('session_token',default='')

def secret():
    value=os.getenv('CEDARTECH_SESSION_SECRET','')
    if len(value)<32: raise ValueError('Set CEDARTECH_SESSION_SECRET (32+ characters)')
    return value.encode()

def issue(customer,role,actor=None):
    body=base64.urlsafe_b64encode(json.dumps({'sub':customer,'role':role,'actor':actor or role,'exp':time.time()+3600}).encode()).decode()
    return body+'.'+hmac.new(secret(),body.encode(),hashlib.sha256).hexdigest()

def verify(token):
    try:
        body,sig=token.split('.'); expected=hmac.new(secret(),body.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig,expected): return None
        data=json.loads(base64.urlsafe_b64decode(body)); return data if data['exp']>time.time() else None
    except Exception: return None

def hash_password(password,salt): return hashlib.pbkdf2_hmac('sha256',password.encode(),salt,310000).hex()

def provision():
    with closing(get_connection()) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS accounts (username TEXT PRIMARY KEY, customer_id TEXT, role TEXT, salt TEXT, digest TEXT)')
        for user,cid,role in [('customer','C001','customer'),('support','C001','support'),('admin','C001','admin')]:
            if c.execute('SELECT 1 FROM accounts WHERE username=?',(user,)).fetchone(): continue
            password=secrets.token_urlsafe(15); salt=secrets.token_bytes(16)
            c.execute('INSERT INTO accounts VALUES (?,?,?,?,?)',(user,cid,role,salt.hex(),hash_password(password,salt)))
            print(f'{user}: {password}')

def login(username,password):
    with closing(get_connection()) as c:
        row=c.execute('SELECT * FROM accounts WHERE username=?',(username,)).fetchone()
    if row and hmac.compare_digest(row['digest'],hash_password(password,bytes.fromhex(row['salt']))): return issue(row['customer_id'],row['role'],row['username'])
    return None

def headers():
    token=session_token.get() or os.getenv('CEDARTECH_SERVICE_TOKEN','')
    return {'Authorization':'Bearer '+token} if token else {}

# Local adapters expose existing API contracts, not external ERP connections.
SERVICE_ROUTES={'PIM':'/products','WMS':'/inventory/','OMS':'/orders/','CRM':'/support/tickets','Pricing':'/promotions/','Returns':'/returns/'}
lock=threading.Lock(); incidents={}
def observe(service,failed):
    with lock:
        state=incidents.setdefault(service,{'consecutive_failures':0,'opened_at':0,'status':'HEALTHY'})
        if failed:
            state['consecutive_failures']+=1
            if state['consecutive_failures']>=3: state.update(status='OPEN',opened_at=time.monotonic())
        else: state.update(status='HEALTHY',consecutive_failures=0,opened_at=0)
def blocked(service):
    with lock:
        state=incidents.get(service,{})
        return state.get('status')=='OPEN' and time.monotonic()-state['opened_at']<15

def snapshot():
    with lock: return {k:dict(v) for k,v in incidents.items()}
if __name__=='__main__': provision()


def audit_staff_action(identity, customer_id, method, path, status):
    """Persist operational metadata only; never log tokens or message bodies."""
    with closing(get_connection()) as c, c:
        c.execute("""CREATE TABLE IF NOT EXISTS staff_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            actor TEXT NOT NULL, role TEXT NOT NULL,
            customer_id TEXT NOT NULL, method TEXT NOT NULL,
            path TEXT NOT NULL, status_code INTEGER NOT NULL)""")
        c.execute("INSERT INTO staff_audit (actor,role,customer_id,method,path,status_code) VALUES (?,?,?,?,?,?)",
                  (identity.get('actor', identity['role']), identity['role'], customer_id, method, path, status))
