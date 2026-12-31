from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
import os, psycopg2, time, re
import redis
from pydantic import BaseModel, Field, field_validator
from typing import List
from minio import Minio
from minio.error import S3Error
from datetime import datetime, timedelta
import jwt
from passlib.context import CryptContext
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

app = FastAPI(title="Budget App API", version="0.1.0")
origins_env = os.getenv('CORS_ORIGINS','*')
allow_origins = [o.strip() for o in origins_env.split(',') if o.strip()]
if allow_origins == ['*']:
    allow_origins = ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Redis-backed rate limiter
redis_client = redis.Redis(host=os.getenv('REDIS_HOST','redis'), port=6379, db=0, decode_responses=True)
RATE_LIMIT = 60  # requests per minute per IP
RATE_LIMIT_TOKEN = 120  # requests per minute per token

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host
    key_ip = f"rl:ip:{client_ip}"
    now = int(time.time())
    pipe = redis_client.pipeline()
    pipe.zremrangebyscore(key_ip, 0, now-60)
    pipe.zcard(key_ip)
    pipe.zadd(key_ip, {str(now): now})
    pipe.expire(key_ip, 60)
    _, count, _, _ = pipe.execute()
    remaining_ip = max(0, RATE_LIMIT - count)
    if count > RATE_LIMIT:
        resp = Response(content="Too Many Requests", status_code=429)
        resp.headers["X-RateLimit-Limit"] = str(RATE_LIMIT)
        resp.headers["X-RateLimit-Remaining"] = "0"
        resp.headers["Retry-After"] = "60"
        return resp
    # per token limit if Authorization present
    auth = request.headers.get('authorization','')
    token_remaining = None
    token_limit = None
    if auth.startswith('Bearer '):
        token = auth.split(' ')[1]
        # Use first 32 chars for key to avoid too long keys
        key_tok = f"rl:tok:{token[:32]}"
        pipe = redis_client.pipeline()
        pipe.zremrangebyscore(key_tok, 0, now-60)
        pipe.zcard(key_tok)
        pipe.zadd(key_tok, {str(now): now})
        pipe.expire(key_tok, 60)
        _, tcount, _, _ = pipe.execute()
        token_remaining = max(0, RATE_LIMIT_TOKEN - tcount)
        token_limit = RATE_LIMIT_TOKEN
        if tcount > RATE_LIMIT_TOKEN:
            resp = Response(content="Too Many Requests", status_code=429)
            resp.headers["X-RateLimit-Limit"] = str(RATE_LIMIT_TOKEN)
            resp.headers["X-RateLimit-Remaining"] = "0"
            resp.headers["Retry-After"] = "60"
            return resp
    response = await call_next(request)
    # Add rate limit headers
    response.headers["X-RateLimit-IP-Limit"] = str(RATE_LIMIT)
    response.headers["X-RateLimit-IP-Remaining"] = str(remaining_ip)
    if token_limit is not None:
        response.headers["X-RateLimit-Token-Limit"] = str(token_limit)
        response.headers["X-RateLimit-Token-Remaining"] = str(token_remaining)
    return response

security = HTTPBearer(auto_error=False)
SECRET_KEY = os.getenv('JWT_SECRET','change-me')
pwd_context = CryptContext(schemes=['pbkdf2_sha256'], deprecated='auto')

def get_conn():
    dsn = os.getenv('DATABASE_URL','postgresql://postgres:postgres@db:5432/budget_app')
    return psycopg2.connect(dsn)

# Taux de conversion vers XOF, valeurs indicatives
RATES = {
    'XOF': 1.0,
    'USD': 623.0,
    'EUR': 655.0,
}

def convert_to_xof(amount, currency):
    rate = RATES.get(currency.upper(), 1.0)
    return round(float(amount) * rate, 2)

def create_token(user_id:int):
    payload = {"sub":user_id,"exp":datetime.utcnow()+timedelta(days=7)}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)):
    if not creds:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")
    try:
        data = jwt.decode(creds.credentials, SECRET_KEY, algorithms=["HS256"])
        return {"user_id":data["sub"]}
    except:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

def require_project_access(project_id:int, user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM project_members WHERE project_id=%s AND user_id=%s", (project_id, user["user_id"]))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=403, detail="No access")
    conn.close()
    return True

def security_check(value: str) -> None:
    # Simple heuristic for suspicious patterns
    if not isinstance(value, str):
        return
    if len(value) > 2000:
        raise HTTPException(status_code=400, detail="Input too long")
    lowered = value.lower()
    patterns = ["<script", "javascript:", "onerror=", "onload=", "union select", "drop table", "--", "/*", "*/", "<img", "<svg", "data:text/html"]
    for p in patterns:
        if p in lowered:
            raise HTTPException(status_code=400, detail="Suspicious input detected")

class ProjectOut(BaseModel):
    id: int
    name: str
    category: str | None
    budget_initial_xof: float
    advance_xof: float
    remaining_xof: float
    status: str | None
    parent_id: int | None = None
    budget_currency: str | None = "XOF"
    advance_currency: str | None = "XOF"
    start_date: str | None = None
    end_date: str | None = None
    funding_source: str | None = None
    is_archived: bool = False

@app.get("/health")
def health():
    return {"status":"ok"}

@app.get("/ready")
def ready():
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        conn.close()
        return {"status":"ready"}
    except Exception as e:
        raise HTTPException(status_code=503, detail="not ready")

REQUEST_COUNT = Counter('http_requests_total','Total HTTP requests', ['method','endpoint'])

@app.middleware('http')
async def metrics_middleware(request, call_next):
    REQUEST_COUNT.labels(method=request.method, endpoint=request.url.path).inc()
    response = await call_next(request)
    return response

@app.get('/metrics')
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

class UserRegister(BaseModel):
    email: str
    password: str
    full_name: str | None = None

class UserLogin(BaseModel):
    email: str
    password: str

@app.post("/auth/register")
def register(user: UserRegister):
    conn = get_conn()
    cur = conn.cursor()
    try:
        pwd_hash = pwd_context.hash(user.password)
        cur.execute("INSERT INTO users(email,password_hash,full_name) VALUES (%s,%s,%s) RETURNING id", (user.email, pwd_hash, user.full_name))
        user_id = cur.fetchone()[0]
        # Auto-join first project as owner if exists
        cur.execute("SELECT id FROM projects ORDER BY id LIMIT 1")
        row = cur.fetchone()
        if row:
            cur.execute("INSERT INTO project_members(project_id,user_id,role) VALUES (%s,%s,'owner') ON CONFLICT DO NOTHING", (row[0], user_id))
        conn.commit()
    except psycopg2.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="Email already registered")
    conn.close()
    token = create_token(user_id)
    return {"access_token":token,"token_type":"bearer"}

@app.post("/auth/login")
def login(user: UserLogin):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id,password_hash FROM users WHERE email=%s", (user.email,))
    row = cur.fetchone()
    conn.close()
    if not row or not pwd_context.verify(user.password, row[1]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_token(row[0])
    return {"access_token":token,"token_type":"bearer"}

@app.get("/me")
def me(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id,email,full_name,created_at FROM users WHERE id=%s", (user["user_id"],))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(404,"User not found")
    return {"id":row[0],"email":row[1],"full_name":row[2],"created_at":row[3]}

@app.get("/projects", response_model=List[ProjectOut])
def list_projects(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT p.id,p.name,p.category,p.budget_initial_xof,p.advance_xof,p.remaining_xof,p.status,p.parent_id,p.budget_currency,p.advance_currency,p.start_date,p.end_date,p.funding_source,p.is_archived
        FROM projects p
        JOIN project_members pm ON pm.project_id=p.id
        WHERE pm.user_id=%s
    """, (user["user_id"],))
    rows = cur.fetchall()
    conn.close()
    return [{"id":r[0],"name":r[1],"category":r[2],"budget_initial_xof":float(r[3] or 0),"advance_xof":float(r[4] or 0),"remaining_xof":float(r[5] or 0),"status":r[6],"parent_id":r[7],"budget_currency":r[8],"advance_currency":r[9],"start_date":str(r[10]) if r[10] else None,"end_date":str(r[11]) if r[11] else None,"funding_source":r[12],"is_archived":bool(r[13])} for r in rows]

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    category: str | None = Field(None, max_length=100)
    budget_initial_xof: float = Field(0.0, ge=0)
    advance_xof: float = Field(0.0, ge=0)
    status: str | None = Field("active", pattern=r'^(active|paused|closed)$')
    parent_id: int | None = None
    budget_currency: str = Field("XOF", pattern=r'^[A-Z]{3}$')
    advance_currency: str = Field("XOF", pattern=r'^[A-Z]{3}$')
    start_date: str | None = Field(None, pattern=r'^\d{4}-\d{2}-\d{2}$')
    end_date: str | None = Field(None, pattern=r'^\d{4}-\d{2}-\d{2}$')
    funding_source: str | None = Field(None, pattern=r'^(Salaire|Epargne|Don|Revenu extra|Autres)$')

    @field_validator('name')
    @classmethod
    def name_sanitize(cls, v):
        if not re.match(r'^[ -~\s]+$', v):
            raise ValueError('Invalid characters in name')
        return v.strip()

class TransactionCreate(BaseModel):
    project_id: int = Field(..., gt=0)
    description: str = Field(..., min_length=1, max_length=500)
    amount_xof: float = Field(..., gt=0)
    transaction_date: str
    currency: str = Field("XOF", pattern=r'^[A-Z]{3}$')
    tags: list[str] | None = Field(None, max_length=20)
    transaction_type: str = Field("simple", pattern=r'^(simple|recurring)$')
    recurrence_frequency: str | None = Field(None, pattern=r'^(weekly|monthly|annual)$')
    payment_method_id: int | None = None
    payee_id: int | None = None
    funding_source: str | None = Field(None, pattern=r'^(Salaire|Epargne|Don|Revenu extra|Autres)$')

    @field_validator('description')
    @classmethod
    def desc_sanitize(cls, v):
        if not re.match(r'^[ -~\s]+$', v):
            raise ValueError('Invalid characters in description')
        return v.strip()

    @field_validator('tags')
    @classmethod
    def tags_validate(cls, v):
        if v:
            cleaned = []
            for t in v:
                if not isinstance(t, str): continue
                t_clean = re.sub(r'[^a-zA-Z0-9_-]', '', t).strip()
                if t_clean and len(t_clean) <= 50:
                    cleaned.append(t_clean)
            # dedupe
            seen=set()
            uniq=[]
            for c in cleaned:
                if c not in seen:
                    seen.add(c); uniq.append(c)
            return uniq[:20]
        return v

    @field_validator('transaction_date')
    @classmethod
    def date_validate(cls, v):
        # simple YYYY-MM-DD check
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', v):
            raise ValueError('Invalid date format, expected YYYY-MM-DD')
        return v
@app.post("/transactions")
def create_transaction(payload: TransactionCreate, user=Depends(get_current_user)):
    # Vérifier accès projet
    require_project_access(payload.project_id, user)
    security_check(payload.description)
    if payload.tags:
        if isinstance(payload.tags, list):
            for tag in payload.tags:
                security_check(str(tag))
        else:
            security_check(str(payload.tags))
    amount_original = float(payload.amount_xof)
    currency = payload.currency.upper()
    amount_xof = convert_to_xof(amount_original, currency)
    conn = get_conn()
    cur = conn.cursor()
    funding_source = payload.funding_source
    if not funding_source:
        cur.execute("SELECT funding_source FROM projects WHERE id=%s", (payload.project_id,))
        row = cur.fetchone()
        funding_source = row[0] if row else None
    cur.execute("""
        INSERT INTO transactions (project_id, description, amount_original, currency_original, amount_xof, transaction_date, tags, transaction_type, recurrence_frequency, payment_method_id, payee_id, funding_source)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING id
    """, (payload.project_id, payload.description, amount_original, currency, amount_xof, payload.transaction_date, payload.tags, payload.transaction_type, payload.recurrence_frequency, payload.payment_method_id, payload.payee_id, funding_source))
    tx_id = cur.fetchone()[0]
    conn.commit()
    conn.close()
    return {"id":tx_id, "project_id":payload.project_id, "description":payload.description,
            "amount_original":amount_original, "currency_original":currency,
            "amount_xof":amount_xof, "transaction_date":payload.transaction_date, "tags":payload.tags,
            "transaction_type":payload.transaction_type, "recurrence_frequency":payload.recurrence_frequency,
            "payment_method_id":payload.payment_method_id, "payee_id":payload.payee_id, "funding_source":funding_source}

@app.post("/projects", response_model=ProjectOut)
def create_project(payload: ProjectCreate, user=Depends(get_current_user)):
    security_check(payload.name)
    if payload.category:
        security_check(payload.category)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO projects (name, category, budget_initial_xof, advance_xof, status, parent_id, budget_currency, advance_currency, start_date, end_date, funding_source)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING id
    """, (payload.name, payload.category, payload.budget_initial_xof, payload.advance_xof, payload.status, payload.parent_id, payload.budget_currency, payload.advance_currency, payload.start_date, payload.end_date, payload.funding_source))
    project_id = cur.fetchone()[0]
    cur.execute("INSERT INTO project_members(project_id,user_id,role) VALUES (%s,%s,'owner') ON CONFLICT DO NOTHING",
                (project_id, user["user_id"]))
    conn.commit()
    conn.close()
    return {"id":project_id,"name":payload.name,"category":payload.category,
            "budget_initial_xof":float(payload.budget_initial_xof),"advance_xof":float(payload.advance_xof),
            "remaining_xof":float(payload.budget_initial_xof - payload.advance_xof),"status":payload.status,
            "parent_id":payload.parent_id,"budget_currency":payload.budget_currency,"advance_currency":payload.advance_currency,
            "start_date":payload.start_date,"end_date":payload.end_date,"funding_source":payload.funding_source}

@app.get("/projects/{project_id}")
def get_project(project_id:int, user=Depends(get_current_user)):
    require_project_access(project_id, user)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id,name,category,budget_initial_xof,advance_xof,remaining_xof,status,parent_id,budget_currency,advance_currency,start_date,end_date,funding_source FROM projects WHERE id=%s", (project_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Not found")
    return {"id":row[0],"name":row[1],"category":row[2],"budget_initial_xof":float(row[3] or 0),"advance_xof":float(row[4] or 0),"remaining_xof":float(row[5] or 0),"status":row[6],"parent_id":row[7],"budget_currency":row[8],"advance_currency":row[9],"start_date":str(row[10]) if row[10] else None,"end_date":str(row[11]) if row[11] else None,"funding_source":row[12]}

@app.put("/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id:int, payload: ProjectCreate, user=Depends(get_current_user)):
    require_project_access(project_id, user)
    security_check(payload.name)
    if payload.category:
        security_check(payload.category)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        UPDATE projects SET name=%s, category=%s, budget_initial_xof=%s, advance_xof=%s, status=%s, parent_id=%s, budget_currency=%s, advance_currency=%s, start_date=%s, end_date=%s, funding_source=%s WHERE id=%s
    """, (payload.name, payload.category, payload.budget_initial_xof, payload.advance_xof, payload.status, payload.parent_id, payload.budget_currency, payload.advance_currency, payload.start_date, payload.end_date, payload.funding_source, project_id))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(404, "Not found")
    conn.commit()
    conn.close()
    return {"id":project_id,"name":payload.name,"category":payload.category,"budget_initial_xof":float(payload.budget_initial_xof),"advance_xof":float(payload.advance_xof),"remaining_xof":float(payload.budget_initial_xof - payload.advance_xof),"status":payload.status,"parent_id":payload.parent_id,"budget_currency":payload.budget_currency,"advance_currency":payload.advance_currency,"start_date":payload.start_date,"end_date":payload.end_date,"funding_source":payload.funding_source}

@app.delete("/projects/{project_id}")
def delete_project(project_id:int, user=Depends(get_current_user)):
    require_project_access(project_id, user)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM projects WHERE id=%s", (project_id,))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(404, "Not found")
    conn.commit()
    conn.close()
    return {"deleted":True, "id":project_id}

@app.post("/projects/bulk-delete")
def bulk_delete_projects(payload: dict, user=Depends(get_current_user)):
    ids = payload.get("ids", [])
    if not isinstance(ids, list) or not ids:
        raise HTTPException(400, "ids required")
    conn = get_conn()
    cur = conn.cursor()
    deleted = []
    for pid in ids:
        try:
            require_project_access(pid, user)
            cur.execute("DELETE FROM projects WHERE id=%s", (pid,))
            if cur.rowcount:
                deleted.append(pid)
        except Exception:
            continue
    conn.commit()
    conn.close()
    return {"deleted": deleted}

@app.post("/projects/bulk-archive")
def bulk_archive_projects(payload: dict, user=Depends(get_current_user)):
    ids = payload.get("ids", [])
    archived_flag = payload.get("archived", True)
    if not isinstance(ids, list) or not ids:
        raise HTTPException(400, "ids required")
    conn = get_conn()
    cur = conn.cursor()
    archived = []
    for pid in ids:
        try:
            require_project_access(pid, user)
            cur.execute("UPDATE projects SET is_archived=%s WHERE id=%s", (archived_flag, pid))
            if cur.rowcount:
                archived.append(pid)
        except Exception:
            continue
    conn.commit()
    conn.close()
    return {"archived": archived, "is_archived": archived_flag}

@app.post("/projects/{project_id}/archive")
def archive_project(project_id:int, payload: dict | None = None, user=Depends(get_current_user)):
    require_project_access(project_id, user)
    flag = True
    if payload and "archived" in payload:
        flag = bool(payload["archived"])
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE projects SET is_archived=%s WHERE id=%s", (flag, project_id))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(404, "Not found")
    conn.commit()
    conn.close()
    return {"id":project_id, "is_archived":flag}

@app.get("/payment_methods")
def list_payment_methods(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM payment_methods")
    rows = cur.fetchall()
    conn.close()
    return [{"id":r[0],"name":r[1]} for r in rows]

@app.get("/payees")
def list_payees(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM payees")
    rows = cur.fetchall()
    conn.close()
    return [{"id":r[0],"name":r[1]} for r in rows]

@app.get("/transactions")
def list_transactions(project_id: int | None = None, user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    if project_id is not None:
        require_project_access(project_id, user)
        cur.execute("""
            SELECT t.id, t.description, t.amount_original, t.currency_original, t.amount_xof, t.transaction_date, t.tags, t.transaction_type, t.recurrence_frequency, t.payment_method_id, pmtd.name, t.payee_id, pye.name, p.name, COALESCE(t.funding_source, p.funding_source), t.project_id, t.is_archived
            FROM transactions t
            JOIN projects p ON p.id=t.project_id
            LEFT JOIN payment_methods pmtd ON pmtd.id = t.payment_method_id
            LEFT JOIN payees pye ON pye.id = t.payee_id
            WHERE t.project_id=%s
            ORDER BY t.transaction_date DESC
        """, (project_id,))
    else:
        cur.execute("""
            SELECT t.id, t.description, t.amount_original, t.currency_original, t.amount_xof, t.transaction_date, t.tags, t.transaction_type, t.recurrence_frequency, t.payment_method_id, pmtd.name, t.payee_id, pye.name, p.name, COALESCE(t.funding_source, p.funding_source), t.project_id, t.is_archived
            FROM transactions t
            JOIN projects p ON p.id=t.project_id
            JOIN project_members pm ON pm.project_id=p.id
            LEFT JOIN payment_methods pmtd ON pmtd.id = t.payment_method_id
            LEFT JOIN payees pye ON pye.id = t.payee_id
            WHERE pm.user_id=%s
            ORDER BY t.transaction_date DESC
        """, (user["user_id"],))
    rows = cur.fetchall()
    conn.close()
    return [{"id":r[0],"description":r[1],"amount_original":float(r[2] or 0),"currency_original":r[3],"amount_xof":float(r[4] or 0),"transaction_date":str(r[5]),"tags":r[6],"transaction_type":r[7],"recurrence_frequency":r[8],"payment_method_id":r[9],"payment_method_name":r[10],"payee_id":r[11],"payee_name":r[12],"project":r[13],"funding_source":r[14],"project_id":r[15],"is_archived":bool(r[16])} for r in rows]

@app.get("/projects/{project_id}/transactions")
def list_project_transactions(project_id:int, user=Depends(get_current_user)):
    return list_transactions(project_id=project_id, user=user)

@app.put("/transactions/{tid}")
def update_transaction(tid:int, payload: TransactionCreate, user=Depends(get_current_user)):
    require_project_access(payload.project_id, user)
    security_check(payload.description)
    if payload.tags:
        for tag in payload.tags:
            security_check(str(tag))
    amount_original = float(payload.amount_xof)
    currency = payload.currency.upper()
    amount_xof = convert_to_xof(amount_original, currency)
    conn = get_conn()
    cur = conn.cursor()
    funding_source = payload.funding_source
    if not funding_source:
        cur.execute("SELECT funding_source FROM projects WHERE id=%s", (payload.project_id,))
        row = cur.fetchone()
        funding_source = row[0] if row else None
    cur.execute("""UPDATE transactions SET project_id=%s, description=%s, amount_original=%s, currency_original=%s, amount_xof=%s, transaction_date=%s, tags=%s, transaction_type=%s, recurrence_frequency=%s, payment_method_id=%s, payee_id=%s, funding_source=%s WHERE id=%s""", (payload.project_id, payload.description, amount_original, currency, amount_xof, payload.transaction_date, payload.tags, payload.transaction_type, payload.recurrence_frequency, payload.payment_method_id, payload.payee_id, funding_source, tid))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(404, "Not found")
    conn.commit()
    conn.close()
    return {"id":tid, "project_id":payload.project_id, "description":payload.description, "amount_original":amount_original, "currency_original":currency, "amount_xof":amount_xof, "transaction_date":payload.transaction_date, "tags":payload.tags, "transaction_type":payload.transaction_type, "recurrence_frequency":payload.recurrence_frequency, "payment_method_id":payload.payment_method_id, "payee_id":payload.payee_id, "funding_source":funding_source}

@app.delete("/transactions/{tid}")
def delete_transaction(tid:int, user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT project_id FROM transactions WHERE id=%s", (tid,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Not found")
    require_project_access(row[0], user)
    cur.execute("DELETE FROM transactions WHERE id=%s", (tid,))
    conn.commit()
    conn.close()
    return {"deleted":True, "id":tid}

@app.post("/transactions/bulk-delete")
def bulk_delete_transactions(payload: dict, user=Depends(get_current_user)):
    ids = payload.get("ids", [])
    if not isinstance(ids, list) or not ids:
        raise HTTPException(400, "ids required")
    conn = get_conn()
    cur = conn.cursor()
    deleted = []
    for tid in ids:
        cur.execute("SELECT project_id FROM transactions WHERE id=%s", (tid,))
        row = cur.fetchone()
        if not row:
            continue
        try:
            require_project_access(row[0], user)
            cur.execute("DELETE FROM transactions WHERE id=%s", (tid,))
            if cur.rowcount:
                deleted.append(tid)
        except Exception:
            continue
    conn.commit()
    conn.close()
    return {"deleted": deleted}

@app.post("/transactions/bulk-archive")
def bulk_archive_transactions(payload: dict, user=Depends(get_current_user)):
    ids = payload.get("ids", [])
    archived_flag = payload.get("archived", True)
    if not isinstance(ids, list) or not ids:
        raise HTTPException(400, "ids required")
    conn = get_conn()
    cur = conn.cursor()
    archived = []
    for tid in ids:
        cur.execute("SELECT project_id FROM transactions WHERE id=%s", (tid,))
        row = cur.fetchone()
        if not row:
            continue
        try:
            require_project_access(row[0], user)
            cur.execute("UPDATE transactions SET is_archived=%s WHERE id=%s", (archived_flag, tid))
            if cur.rowcount:
                archived.append(tid)
        except Exception:
            continue
    conn.commit()
    conn.close()
    return {"archived": archived, "is_archived": archived_flag}

@app.post("/transactions/{tid}/archive")
def archive_transaction(tid:int, payload: dict | None = None, user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT project_id FROM transactions WHERE id=%s", (tid,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Not found")
    require_project_access(row[0], user)
    flag = True
    if payload and "archived" in payload:
        flag = bool(payload["archived"])
    cur.execute("UPDATE transactions SET is_archived=%s WHERE id=%s", (flag, tid))
    conn.commit()
    conn.close()
    return {"id":tid, "is_archived":flag}

@app.get("/reports/summary")
def summary(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(budget_initial_xof),0) FROM projects p JOIN project_members pm ON pm.project_id=p.id WHERE pm.user_id=%s", (user["user_id"],))
    total_budget = cur.fetchone()[0]
    cur.execute("SELECT COALESCE(SUM(t.amount_xof),0) FROM transactions t JOIN projects p ON p.id=t.project_id JOIN project_members pm ON pm.project_id=p.id WHERE pm.user_id=%s", (user["user_id"],))
    total_spent = cur.fetchone()[0]
    conn.close()
    return {"total_budget":float(total_budget),"total_spent":float(total_spent),"deficit":float(total_spent-total_budget)}

@app.get("/reports/alerts")
def budget_alerts(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT p.id, p.name, p.budget_initial_xof, COALESCE(SUM(t.amount_xof),0)
        FROM projects p
        JOIN project_members pm ON pm.project_id=p.id
        LEFT JOIN transactions t ON t.project_id=p.id
        WHERE pm.user_id=%s AND p.budget_initial_xof > 0
        GROUP BY p.id, p.name, p.budget_initial_xof
    """, (user["user_id"],))
    alerts = []
    for pid, name, budget, spent in cur.fetchall():
        pct = round((float(spent)/float(budget))*100, 1)
        if pct >= 80:
            alerts.append({"project_id":pid, "name":name, "budget":float(budget), "spent":float(spent), "pct":pct, "level":"critical", "message":f"Budget proche limite: {pct}% utilise"})
        elif pct >= 60:
            alerts.append({"project_id":pid, "name":name, "budget":float(budget), "spent":float(spent), "pct":pct, "level":"warning", "message":f"Budget a surveiller: {pct}% utilise"})
    conn.close()
    return {"alerts": sorted(alerts, key=lambda a: -a["pct"])}

@app.get("/reports/accounting")
def accounting_export(user=Depends(get_current_user)):
    import csv, io
    from fastapi.responses import StreamingResponse
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.transaction_date, p.name, t.description, t.amount_original, t.currency_original, t.amount_xof,
               pmtd.name, pye.name, t.tags
        FROM transactions t
        JOIN projects p ON p.id=t.project_id
        JOIN project_members pm ON pm.project_id=p.id
        LEFT JOIN payment_methods pmtd ON pmtd.id = t.payment_method_id
        LEFT JOIN payees pye ON pye.id = t.payee_id
        WHERE pm.user_id=%s
        ORDER BY t.transaction_date DESC
    """, (user["user_id"],))
    rows = cur.fetchall()
    conn.close()
    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Date','Projet','Description','Montant_Original','Devise','Montant_XOF','Moyen_Paiement','Contrepartie','Tags'])
    for r in rows:
        date_, proj, desc, amt_orig, cur_, amt_xof, pay_method, payee, tags = r
        tags_str = ','.join(tags) if tags else ''
        writer.writerow([date_, proj, desc, amt_orig, cur_, amt_xof, pay_method or '', payee or '', tags_str])
    output.seek(0)
    return StreamingResponse(io.BytesIO(output.getvalue().encode('utf-8')), media_type='text/csv', headers={'Content-Disposition':'attachment; filename=export_comptable.csv'})

@app.get("/reports/accounting.xlsx")
def accounting_export_xlsx(user=Depends(get_current_user)):
    from openpyxl import Workbook
    import io
    from fastapi.responses import StreamingResponse
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.transaction_date, p.name, t.description, t.amount_original, t.currency_original, t.amount_xof,
               pmtd.name, pye.name, t.tags, p.category
        FROM transactions t
        JOIN projects p ON p.id=t.project_id
        JOIN project_members pm ON pm.project_id=p.id
        LEFT JOIN payment_methods pmtd ON pmtd.id = t.payment_method_id
        LEFT JOIN payees pye ON pye.id = t.payee_id
        WHERE pm.user_id=%s
        ORDER BY t.transaction_date DESC
    """, (user["user_id"],))
    rows = cur.fetchall()
    conn.close()
    wb = Workbook()
    ws = wb.active
    ws.title = 'Transactions'
    ws.append(['Date','Projet','Categorie','Description','Montant_Original','Devise','Montant_XOF','Moyen_Paiement','Contrepartie','Tags'])
    for r in rows:
        date_, proj, desc, amt_orig, cur_, amt_xof, pay_method, payee, tags, cat = r
        ws.append([str(date_), proj, cat or '', desc, float(amt_orig or 0), cur_, float(amt_xof or 0), pay_method or '', payee or '', ','.join(tags) if tags else ''])
    ws2 = wb.create_sheet('Resume_categories')
    ws2.append(['Categorie','Budget','Depenses','Restant'])
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT category, SUM(budget_initial_xof) FROM projects WHERE id IN (SELECT project_id FROM project_members WHERE user_id=%s) GROUP BY category", (user['user_id'],))
    budget_by_cat = dict(cur.fetchall())
    cur.execute("SELECT p.category, SUM(t.amount_xof) FROM transactions t JOIN projects p ON p.id=t.project_id JOIN project_members pm ON pm.project_id=p.id WHERE pm.user_id=%s GROUP BY p.category", (user['user_id'],))
    spent_by_cat = dict(cur.fetchall())
    conn.close()
    for cat in sorted(set(list(budget_by_cat.keys())+list(spent_by_cat.keys()))):
        b = float(budget_by_cat.get(cat) or 0); s = float(spent_by_cat.get(cat) or 0)
        ws2.append([cat or 'Sans categorie', b, s, b-s])
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return StreamingResponse(out, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={'Content-Disposition':'attachment; filename=export_comptable.xlsx'})

@app.post("/transactions/{tid}/document")
def upload_document(tid:int, file:UploadFile = File(...), user=Depends(get_current_user)):
    # Vérifier accès au projet lié à la transaction
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT project_id FROM transactions WHERE id=%s", (tid,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Transaction not found")
    project_id = row[0]
    require_project_access(project_id, user)
    # Validate file
    allowed_mimes = {'application/pdf','image/jpeg','image/png','image/jpg','text/plain'}
    if file.content_type not in allowed_mimes:
        conn.close()
        raise HTTPException(status_code=400, detail="Unsupported file type")
    # sanitize filename
    filename = os.path.basename(file.filename)
    filename_safe = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
    if not filename_safe:
        filename_safe = 'file'
    # size limit 10MB
    max_size = 10 * 1024 * 1024
    file.file.seek(0, os.SEEK_END)
    size = file.file.tell()
    file.file.seek(0)
    if size > max_size:
        conn.close()
        raise HTTPException(status_code=413, detail="File too large")
    client = Minio(
        os.getenv('MINIO_ENDPOINT','minio:9000'),
        access_key=os.getenv('MINIO_ACCESS_KEY','minioadmin'),
        secret_key=os.getenv('MINIO_SECRET_KEY','minioadmin'),
        secure=False
    )
    bucket = "documents"
    try:
        client.make_bucket(bucket)
    except S3Error:
        pass
    # Nettoyer le nom de fichier
    safe_name = f"{tid}/{int(datetime.utcnow().timestamp())}_{filename_safe}"
    try:
        client.put_object(bucket, safe_name, file.file, length=size, part_size=10*1024*1024)
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}")
    file_url = f"{os.getenv('MINIO_ENDPOINT','minio:9000')}/{bucket}/{safe_name}"
    try:
        cur.execute(
            "INSERT INTO documents(transaction_id, file_url, mime_type) VALUES (%s,%s,%s) RETURNING id",
            (tid, file_url, file.content_type)
        )
        doc_id = cur.fetchone()[0]
        conn.commit()
    except Exception:
        # Rollback orphan object
        try:
            client.remove_object(bucket, safe_name)
        except Exception:
            pass
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail="Database insert failed, object removed")
    conn.close()
    return {"document_id":doc_id,"transaction_id":tid,"filename":file.filename,"url":file_url,"status":"uploaded"}

@app.get("/transactions/{tid}/documents")
def list_documents(tid:int, user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT project_id FROM transactions WHERE id=%s", (tid,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Transaction not found")
    require_project_access(row[0], user)
    cur.execute("SELECT id, file_url, mime_type FROM documents WHERE transaction_id=%s", (tid,))
    docs = [{"id":r[0],"url":r[1],"mime_type":r[2]} for r in cur.fetchall()]
    conn.close()
    return docs

@app.post("/projects/{pid}/document")
def upload_project_document(pid:int, file:UploadFile = File(...), user=Depends(get_current_user)):
    require_project_access(pid, user)
    conn = get_conn()
    cur = conn.cursor()
    # Validate file
    allowed_mimes = {'application/pdf','image/jpeg','image/png','image/jpg','text/plain'}
    if file.content_type not in allowed_mimes:
        conn.close()
        raise HTTPException(status_code=400, detail="Unsupported file type")
    filename = os.path.basename(file.filename)
    filename_safe = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
    if not filename_safe:
        filename_safe = 'file'
    max_size = 10 * 1024 * 1024
    file.file.seek(0, os.SEEK_END)
    size = file.file.tell()
    file.file.seek(0)
    if size > max_size:
        conn.close()
        raise HTTPException(status_code=413, detail="File too large")
    client = Minio(
        os.getenv('MINIO_ENDPOINT','minio:9000'),
        access_key=os.getenv('MINIO_ACCESS_KEY','minioadmin'),
        secret_key=os.getenv('MINIO_SECRET_KEY','minioadmin'),
        secure=False
    )
    bucket = "documents"
    try:
        client.make_bucket(bucket)
    except S3Error:
        pass
    safe_name = f"project_{pid}/{int(datetime.utcnow().timestamp())}_{filename_safe}"
    try:
        client.put_object(bucket, safe_name, file.file, length=size, part_size=10*1024*1024)
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}")
    file_url = f"{os.getenv('MINIO_ENDPOINT','minio:9000')}/{bucket}/{safe_name}"
    try:
        cur.execute(
            "INSERT INTO documents(project_id, file_url, mime_type) VALUES (%s,%s,%s) RETURNING id",
            (pid, file_url, file.content_type)
        )
        doc_id = cur.fetchone()[0]
        conn.commit()
    except Exception:
        try:
            client.remove_object(bucket, safe_name)
        except Exception:
            pass
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail="Database insert failed, object removed")
    conn.close()
    return {"document_id":doc_id,"project_id":pid,"filename":file.filename,"url":file_url,"status":"uploaded"}

@app.get("/projects/{pid}/documents")
def list_project_documents(pid:int, user=Depends(get_current_user)):
    require_project_access(pid, user)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, file_url, mime_type FROM documents WHERE project_id=%s", (pid,))
    docs = [{"id":r[0],"url":r[1],"mime_type":r[2]} for r in cur.fetchall()]
    conn.close()
    return docs
