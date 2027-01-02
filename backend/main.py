from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
import os, psycopg2, time, re, uuid
from datetime import date as _date_cls
from recurring_purchases import (Purchase as _Purchase, Bill as _Bill, PaymentKind as _PaymentKind,
    BillType as _BillType, ValidationError as _PurchaseValidationError,
    history as _purchase_history, shopping_list_hints as _shopping_list_hints)
from expenses import (Expense as _Expense, ExpenseKind as _ExpenseKind,
    PaymentKind as _ExpensePaymentKind, ValidationError as _ExpenseValidationError,
    filter_expenses as _filter_expenses, totals_by_kind as _totals_by_kind,
    totals_by_category as _totals_by_category)
from budget_rules import (
    compute_consumed, usage_rate, needs_approval, eligible_approvers,
    validate_approval, effective_overrun_threshold, alert_level, operation_fingerprint,
    plan_archive, plan_restore, restore_child_parent, restore_exceeds_parent,
    resolve_rate, freeze_on_edit, validate_advance, zero_budget_first_expense,
    descendants,
)
import redis
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List
from minio import Minio
from minio.error import S3Error
from datetime import datetime, timedelta
from decimal import Decimal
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


def _close_quietly(conn):
    """Ferme sans jamais masquer une erreur en cours : un echec de close
    ne doit ni avaler l'exception originale ni faire echouer un commit."""
    try:
        conn.close()
    except Exception:
        pass


def _rollback_and_close(conn):
    """Rollback puis fermeture, dans cet ordre, sans masquer l'erreur
    originale : meme si rollback() leve, close() est tente et l'erreur
    d'origine est preservee par l'appelant."""
    try:
        conn.rollback()
    except Exception:
        pass
    finally:
        _close_quietly(conn)

# Taux de conversion vers XOF, valeurs indicatives
RATES = {
    'XOF': 1.0,
    'USD': 623.0,
    'EUR': 655.957,
}

def convert_to_xof(amount, currency):
    rate = RATES.get(currency.upper(), 1.0)
    return round(float(amount) * rate, 2)

def _resolve_rate(conn, currency, transaction_date, bank_rate=None):
    """Taux pour une nouvelle saisie : taux bancaire réel si fourni,
    sinon taux stocké (USD) ou parité EUR. En panne, dernier taux daté + avertissement."""
    if bank_rate is not None:
        return float(bank_rate), None
    cur = str(currency or 'XOF').upper()
    if cur == 'XOF':
        return 1.0, None
    try:
        tx_date = _date_cls.fromisoformat(str(transaction_date))
    except Exception:
        return RATES.get(cur, 1.0), 'Date invalide, taux de repli utilise'
    stored = {}
    try:
        c = conn.cursor()
        c.execute("SELECT date, rate FROM exchange_rates WHERE currency_from=%s AND currency_to='XOF'", (cur,))
        for d, r in c.fetchall():
            stored[d] = float(r)
    except Exception:
        stored = {}
    res = resolve_rate(cur, tx_date, stored)
    if res.get('rate') is None:
        return RATES.get(cur, 1.0), res.get('warning') or 'Aucun taux stocke, taux de repli utilise'
    return float(res['rate']), res.get('warning')

def _fetch_project(conn, project_id, lock=False):
    c = conn.cursor()
    c.execute("SELECT budget_initial_xof, advance_xof, parent_id, is_archived, archived_batch, overrun_threshold_pct, created_by_admin FROM projects WHERE id=%s" + (" FOR UPDATE" if lock else ""), (project_id,))
    row = c.fetchone()
    if not row:
        return None
    return {"id": project_id, "budget_initial_xof": float(row[0] or 0), "advance_xof": float(row[1] or 0),
            "parent_id": row[2], "is_archived": bool(row[3]), "archived_batch": row[4],
            "overrun_threshold_pct": float(row[5]) if row[5] is not None else None, "created_by_admin": bool(row[6])}

def _lock_project_chain(conn, *project_ids):
    """Verrouille les chaines de tous les projets donnes (source et/ou cible).

    Fail-closed : aucune erreur, ligne manquante (sauf racine absente -> 404),
    cycle ou hierarchie changee entre decouverte et verrouillage ne peut
    aboutir a une chaine partielle. Aucun repli : toute exception, psycopg2
    ou non, leve une 500 budget_lock_failed.

    Ordre compatible : decouverte sans verrou, puis verrouillage de
    l'union des chaines en ordre d'id croissant (ordre global, sans
    dependance a la hierarchie), puis relecture des parent_id SOUS verrous.
    Si la chaine revalidee differe de la decouverte (reparentage entre les
    deux phases) ou revele un ancetre non verrouille, on echoue ferme
    plutot que de verrouiller hors ordre. Retourne la chaine de la
    premiere racine donnee, racine -> feuille."""
    roots = [pid for pid in project_ids if pid is not None]
    if not roots:
        raise HTTPException(status_code=500, detail="budget_lock_failed")
    # Phase 1 : decouverte sans verrou.
    discovered = {}
    for root in roots:
        chain, seen, current = [], set(), root
        while current is not None:
            if current in seen:
                raise HTTPException(status_code=500, detail="budget_lock_failed: cycle de hierarchie")
            seen.add(current)
            try:
                c = conn.cursor()
                c.execute("SELECT parent_id FROM projects WHERE id=%s", (current,))
                row = c.fetchone()
            except Exception:
                raise HTTPException(status_code=500, detail="budget_lock_failed")
            if not row:
                if current == root:
                    raise HTTPException(status_code=404, detail="Project not found")
                raise HTTPException(status_code=500, detail="budget_lock_failed: parent introuvable")
            chain.append(current)
            current = row[0]
        discovered[root] = list(reversed(chain))  # racine -> feuille
    # Phase 2 : verrouillage de l'union, ordre d'id croissant.
    locked_parent = {}
    for pid in sorted({pid for chain in discovered.values() for pid in chain}):
        try:
            c = conn.cursor()
            c.execute("SELECT id, parent_id FROM projects WHERE id=%s FOR UPDATE", (pid,))
            row = c.fetchone()
        except Exception:
            raise HTTPException(status_code=500, detail="budget_lock_failed")
        if not row:
            raise HTTPException(status_code=500, detail="budget_lock_failed: projet disparu sous verrou")
        locked_parent[row[0]] = row[1]
    # Phase 3 : revalidation sous verrous ; toute divergence = echec ferme.
    for root, expected in discovered.items():
        chain, seen, current = [], set(), root
        while current is not None:
            if current in seen or current not in locked_parent:
                raise HTTPException(status_code=500, detail="budget_lock_failed: hierarchie changee sous verrou")
            seen.add(current)
            chain.append(current)
            current = locked_parent[current]
        if list(reversed(chain)) != expected:
            raise HTTPException(status_code=500, detail="budget_lock_failed: hierarchie changee sous verrou")
    return discovered[roots[0]]

def _subtree_ids(conn, root_id):
    # Fail-closed : un sous-arbre incomplet sous-compterait le consomme et
    # laisserait passer un depassement. Aucun repli [root_id].
    try:
        projects = _all_projects(conn)
    except Exception:
        raise HTTPException(status_code=500, detail="budget_check_failed")
    return [root_id] + [d["id"] for d in descendants(projects, root_id)]

def _validate_budget_chain(conn, target_id, hypothetical, approval_id=None, approval_ids=None, comment=None, exclude_tx_id=None, fingerprint=None, source_id=None):
    """Controle budget+approbation pour la cible ET tous ses ancetres,
    avant toute ecriture. Fail-closed : toute erreur (psycopg2 ou non)
    ou ancetre introuvable leve une 500 ; seul la cible absente est un 404.
    source_id (rattachement) : sa chaine est verrouillee aussi, dans le
    meme ordre global croissant, sans etre budget-controlee ici."""
    chain_ids = _lock_project_chain(conn, target_id, source_id)
    projects_by_id = {}
    for pid in chain_ids:
        try:
            fetched = _fetch_project(conn, pid, lock=True)
        except Exception:
            raise HTTPException(status_code=500, detail="budget_check_failed")
        if fetched is None:
            if pid == target_id:
                raise HTTPException(404, "Project not found")
            raise HTTPException(status_code=500, detail="budget_check_failed: ancetre introuvable sous verrou")
        projects_by_id[pid] = fetched
    target = projects_by_id.get(target_id)
    if target is None:
        raise HTTPException(404, "Project not found")
    if hypothetical.get("id") == "__new__" and not hypothetical.get("is_advance") and target["budget_initial_xof"] <= 0:
        new_budget = zero_budget_first_expense(target["budget_initial_xof"], hypothetical["amount_xof"])
        c = conn.cursor()
        c.execute("UPDATE projects SET budget_initial_xof=%s WHERE id=%s", (new_budget, target_id))
        target["budget_initial_xof"] = new_budget
    for pid in chain_ids:
        proj = projects_by_id[pid]  # presence garantie par la boucle precedente
        txs = []
        for sub_id in _subtree_ids(conn, pid):
            try:
                txs.extend(_project_transactions(conn, sub_id))
            except Exception:
                # Toute erreur (psycopg2 ou non) : un consommé incomplet
                # laisserait passer un dépassement. Fail-closed, comme
                # _fetch_project et _subtree_ids ci-dessus.
                raise HTTPException(status_code=500, detail="budget_check_failed")
        base = [x for x in txs if x["id"] != exclude_tx_id]
        rate = usage_rate(compute_consumed(base + [hypothetical], project_id=None)["consumed"], proj["budget_initial_xof"])
        if needs_approval(rate):
            if not (comment or "").strip():
                raise HTTPException(status_code=422, detail="comment_required: commentaire requis au-dela du budget")
            aid = None
            if isinstance(approval_ids, dict):
                aid = approval_ids.get(str(pid)) or approval_ids.get(pid)
            if aid is None:
                aid = approval_id
            # Fingerprint par ancetre : operation de rattachement/creation
            # referencee a l'ancetre controle.
            _verify_and_consume_approval(conn, aid, pid, fingerprint)

def _global_threshold(conn):
    try:
        c = conn.cursor()
        c.execute("SELECT value FROM app_settings WHERE key='overrun_threshold_pct'")
        row = c.fetchone()
        return float(row[0]) if row else None
    except Exception:
        return None

def _is_admin(conn, user_id):
    c = conn.cursor()
    c.execute("SELECT is_admin FROM users WHERE id=%s", (user_id,))
    row = c.fetchone()
    return bool(row[0]) if row else False

def _eligible_approvers(conn, project_id):
    """Approvers reels (admin / responsable owner), sans repli : une erreur
    base de donnees est une erreur 500, jamais une autorisation implicite."""
    c = conn.cursor()
    c.execute("SELECT created_by_admin FROM projects WHERE id=%s", (project_id,))
    proj_row = c.fetchone()
    if not proj_row:
        raise HTTPException(404, "Project not found")
    created_by_admin = bool(proj_row[0])
    c.execute("SELECT user_id, role FROM project_members WHERE project_id=%s", (project_id,))
    members = [{"user_id": r[0], "role": r[1]} for r in c.fetchall()]
    users = {}
    for uid in {m["user_id"] for m in members}:
        c.execute("SELECT is_admin FROM users WHERE id=%s", (uid,))
        r = c.fetchone()
        users[uid] = {"is_admin": bool(r[0])} if r else {"is_admin": False}
    return eligible_approvers({"created_by_admin": created_by_admin}, members, users)

def _verify_and_consume_approval(conn, approval_id, project_id, fingerprint):
    """Consommation atomique d'une decision journalisee.

    - Verrou de ligne (SELECT ... FOR UPDATE) : une seule transaction
      concurrente passe ; la seconde voit used_at deja pose.
    - Comparaison projet + empreinte de l'operation exacte.
    - UPDATE conditionnel (status='approved' AND used_at IS NULL AND
      operation_fingerprint=...) avec controle de rowcount == 1.
    - Aucun commit ici : la consommation suit l'ecriture dans la meme
      transaction ; si l'ecriture echoue, tout est annule.
    """
    if approval_id is None or not fingerprint:
        raise HTTPException(status_code=403, detail="approval_required: depasse 100 %, validation manuelle requise")
    try:
        c = conn.cursor()
        c.execute("SELECT project_id, status, used_at, operation_fingerprint FROM approvals WHERE id=%s FOR UPDATE", (approval_id,))
        row = c.fetchone()
        if not row or row[0] != project_id or row[1] != "approved" or row[2] is not None or row[3] != fingerprint:
            raise HTTPException(status_code=403, detail="approval_required: decision approuvee introuvable, utilisee ou non applicable a cette operation")
        c.execute("UPDATE approvals SET used_at=NOW() WHERE id=%s AND status='approved' AND used_at IS NULL AND operation_fingerprint=%s", (approval_id, fingerprint))
        if c.rowcount != 1:
            raise HTTPException(status_code=409, detail="approval_already_used")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="approval_verification_failed")

def _require_overrun_approval(conn, project_id, new_rate, approval_id, fingerprint):
    if not needs_approval(new_rate):
        return
    _verify_and_consume_approval(conn, approval_id, project_id, fingerprint)

def _tx_fingerprint(payload, op, tid=None):
    return operation_fingerprint({
        "op": op, "tid": tid, "project_id": payload.project_id,
        "description": payload.description, "amount_original": float(payload.amount_xof),
        "currency_original": payload.currency.upper(), "transaction_date": payload.transaction_date,
        "is_advance": bool(payload.is_advance), "advance_id": payload.advance_id,
        "transaction_type": payload.transaction_type, "recurrence_frequency": payload.recurrence_frequency,
        "payment_method_id": payload.payment_method_id, "payee_id": payload.payee_id,
        "funding_source": payload.funding_source or None,
        "exchange_rate": float(payload.exchange_rate) if payload.exchange_rate is not None else None,
    })

def _project_transactions(conn, project_id):
    c = conn.cursor()
    c.execute("SELECT id, amount_xof, is_advance, advance_id, is_archived, project_id FROM transactions WHERE project_id=%s", (project_id,))
    return [{"id": r[0], "amount_xof": float(r[1] or 0), "is_advance": bool(r[2]), "advance_id": r[3], "is_archived": bool(r[4]), "project_id": r[5]} for r in c.fetchall()]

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
    overrun_threshold_pct: float | None = None
    priority: str | None = None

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
    email: str = Field(..., pattern=r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
    password: str = Field(..., min_length=8)
    full_name: str | None = None

class UserLogin(BaseModel):
    email: str = Field(..., pattern=r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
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
        SELECT p.id,p.name,p.category,p.budget_initial_xof,p.advance_xof,p.remaining_xof,p.status,p.parent_id,p.budget_currency,p.advance_currency,p.start_date,p.end_date,p.funding_source,p.is_archived,p.priority
        FROM projects p
        JOIN project_members pm ON pm.project_id=p.id
        WHERE pm.user_id=%s
    """, (user["user_id"],))
    rows = cur.fetchall()
    conn.close()
    return [{"id":r[0],"name":r[1],"category":r[2],"budget_initial_xof":float(r[3] or 0),"advance_xof":float(r[4] or 0),"remaining_xof":float(r[5] or 0),"status":r[6],"parent_id":r[7],"budget_currency":r[8],"advance_currency":r[9],"start_date":str(r[10]) if r[10] else None,"end_date":str(r[11]) if r[11] else None,"funding_source":r[12],"is_archived":bool(r[13]),"priority":r[14]} for r in rows]

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=100)
    budget_initial_xof: float = Field(0.0, ge=0)
    advance_xof: float = Field(0.0, ge=0)
    status: str | None = Field("active", pattern=r'^(active|paused|closed)$')
    parent_id: int | None = None
    budget_currency: str = Field("XOF", pattern=r'^[A-Z]{3}$')
    advance_currency: str = Field("XOF", pattern=r'^[A-Z]{3}$')
    start_date: str | None = Field(None, pattern=r'^\d{4}-\d{2}-\d{2}$')
    end_date: str = Field(..., pattern=r'^\d{4}-\d{2}-\d{2}$')
    funding_source: str | None = Field(None, pattern=r'^(Salaire|Epargne|Don|Revenu extra|Autres)$')
    overrun_threshold_pct: float | None = Field(None, ge=0, le=100)
    priority: str | None = Field(None, pattern=r'^(haute|moyenne|faible)$')

    @field_validator('start_date', 'end_date')
    @classmethod
    def _date_real(cls, v):
        if v is None:
            return v
        try:
            _date_cls.fromisoformat(v)
        except ValueError:
            raise ValueError('Date invalide (calendrier)')
        return v

    @field_validator('category')
    @classmethod
    def _category_not_blank(cls, v):
        if not v or not v.strip():
            raise ValueError('La catégorie est obligatoire')
        return v.strip()

    @model_validator(mode='after')
    def _end_after_start(self):
        if self.start_date and self.end_date:
            if _date_cls.fromisoformat(self.end_date) <= _date_cls.fromisoformat(self.start_date):
                raise ValueError('La date de fin doit être strictement supérieure à la date de début')
        return self

    @field_validator('priority', mode='before')
    @classmethod
    def _priority_empty_to_none(cls, v):
        return None if v == '' else v

    @field_validator('name')
    @classmethod
    def name_sanitize(cls, v):
        if not re.match(r'^[^\x00-\x1f\x7f]+$', v):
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
    is_advance: bool = False
    advance_id: int | None = None
    exchange_rate: float | None = Field(None, gt=0)
    approval_id: int | None = None
    comment: str | None = Field(None, max_length=1000)

    @field_validator('description')
    @classmethod
    def desc_sanitize(cls, v):
        if not re.match(r'^[^\x00-\x1f\x7f]+$', v):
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

    @field_validator('recurrence_frequency', 'advance_id', 'payment_method_id', 'payee_id', mode='before')
    @classmethod
    def _empty_to_none(cls, v):
        # L'UI envoie '' pour un champ non applicable (fréquence si type
        # simple, avance non liée, moyen de paiement / contrepartie vides) :
        # normaliser en None au lieu de rejeter en 422.
        return None if v == '' else v

    @field_validator('transaction_date')
    @classmethod
    def _transaction_date_not_future(cls, v):
        try:
            parsed = _date_cls.fromisoformat(v)
        except (ValueError, TypeError):
            return v
        if parsed > _date_cls.today() + timedelta(days=1):
            raise ValueError('Date de transaction trop future (au-delà de J+1)')
        return v

    @field_validator('transaction_date')
    @classmethod
    def _transaction_date_real(cls, v):
        try:
            _date_cls.fromisoformat(v)
        except (ValueError, TypeError):
            raise ValueError('Date invalide (calendrier)')
        return v

    @model_validator(mode='after')
    def _transaction_coherence(self):
        if self.transaction_type == 'recurring' and not self.recurrence_frequency:
            raise ValueError('recurrence_frequency requis pour une transaction récurrente')
        if self.transaction_type == 'simple' and self.recurrence_frequency:
            raise ValueError('recurrence_frequency doit être vide pour une transaction simple')
        if self.advance_id is not None and not self.is_advance:
            raise ValueError('advance_id doit être vide si ce n\'est pas une avance')
        if self.currency == 'XOF' and self.exchange_rate is not None:
            raise ValueError('exchange_rate non applicable pour XOF (taux de référence 1)')
        return self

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
    conn = get_conn()
    committed = False
    try:
        _ref = conn.cursor()
        for _table, _value, _label in (("payment_methods", payload.payment_method_id, "payment_method"),
                                       ("payees", payload.payee_id, "payee")):
            if _value is not None:
                _ref.execute(f"SELECT 1 FROM {_table} WHERE id=%s", (_value,))
                if not _ref.fetchone():
                    conn.close()
                    raise HTTPException(status_code=422, detail=f"{_label} introuvable : {_value}")
        cur = conn.cursor()
        funding_source = payload.funding_source
        if not funding_source:
            try:
                cur.execute("SELECT funding_source FROM projects WHERE id=%s", (payload.project_id,))
                row = cur.fetchone()
                funding_source = row[0] if row else None
            except Exception:
                funding_source = None
        if currency not in ("XOF", "USD", "EUR"):
            raise HTTPException(status_code=422, detail="Devise inconnue refusee")
        rate, rate_warning = _resolve_rate(conn, currency, payload.transaction_date, payload.exchange_rate)
        if rate is None:
            raise HTTPException(status_code=422, detail="Taux indisponible")
        from budget_rules import round_franc as _round_franc
        amount_xof = _round_franc(amount_original * rate)
        # Validation avant écriture, fail-closed, avec verrouillage de la chaine.
        _validate_budget_chain(conn, payload.project_id,
                               {"id": "__new__", "project_id": payload.project_id, "amount_xof": amount_xof,
                                "is_advance": payload.is_advance, "advance_id": payload.advance_id, "is_archived": False,
                                "description": payload.description},
                               approval_id=payload.approval_id, comment=payload.comment,
                               fingerprint=_tx_fingerprint(payload, "create"))
        cur.execute("""
            INSERT INTO transactions (project_id, description, amount_original, currency_original, amount_xof, transaction_date, tags, transaction_type, recurrence_frequency, payment_method_id, payee_id, funding_source, is_advance, advance_id, exchange_rate_used)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING id
        """, (payload.project_id, payload.description, amount_original, currency, amount_xof, payload.transaction_date, payload.tags, payload.transaction_type, payload.recurrence_frequency, payload.payment_method_id, payload.payee_id, funding_source, payload.is_advance, payload.advance_id, rate))
        tx_id = cur.fetchone()[0]
        conn.commit()
        committed = True
    except HTTPException:
        _rollback_and_close(conn); raise
    except Exception:
        _rollback_and_close(conn)
        raise HTTPException(status_code=500, detail="transaction_failed")
    finally:
        if committed:
            _close_quietly(conn)
    return {"id":tx_id, "project_id":payload.project_id, "description":payload.description,
            "amount_original":amount_original, "currency_original":currency,
            "amount_xof":amount_xof, "transaction_date":payload.transaction_date, "tags":payload.tags,
            "transaction_type":payload.transaction_type, "recurrence_frequency":payload.recurrence_frequency,
            "payment_method_id":payload.payment_method_id, "payee_id":payload.payee_id, "funding_source":funding_source,
            "is_advance":payload.is_advance, "advance_id":payload.advance_id, "exchange_rate_used":rate, "rate_warning":rate_warning}

def _check_project_name_unique(conn, name, exclude_id=None):
    cur = conn.cursor()
    if exclude_id is None:
        cur.execute("SELECT 1 FROM projects WHERE lower(name)=lower(%s) LIMIT 1", (name,))
    else:
        cur.execute("SELECT 1 FROM projects WHERE lower(name)=lower(%s) AND id<>%s LIMIT 1", (name, exclude_id))
    if cur.fetchone():
        raise HTTPException(status_code=409, detail="Un projet avec ce nom existe déjà")


def _check_project_parent(conn, parent_id, project_id=None):
    """Parent existant, non archivé, sans cycle (ni soi-même)."""
    if parent_id is None:
        return
    if parent_id == project_id:
        raise HTTPException(status_code=422, detail="Un projet ne peut pas être son propre parent")
    cur = conn.cursor()
    cur.execute("SELECT is_archived FROM projects WHERE id=%s", (parent_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=422, detail="Projet parent introuvable")
    if row[0]:
        raise HTTPException(status_code=422, detail="Le projet parent est archivé")
    seen, current = set(), parent_id
    while current is not None:
        if current == project_id or current in seen:
            raise HTTPException(status_code=422, detail="Hiérarchie cyclique détectée")
        seen.add(current)
        cur.execute("SELECT parent_id FROM projects WHERE id=%s", (current,))
        nxt = cur.fetchone()
        current = nxt[0] if nxt else None


@app.post("/projects", response_model=ProjectOut)
def create_project(payload: ProjectCreate, user=Depends(get_current_user)):
    security_check(payload.name)
    if payload.category:
        security_check(payload.category)
    try:
        validate_advance(payload.budget_initial_xof, payload.advance_xof)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    conn = get_conn()
    try:
        _check_project_name_unique(conn, payload.name)
        _check_project_parent(conn, payload.parent_id)
    except HTTPException:
        conn.close(); raise
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO projects (name, category, budget_initial_xof, advance_xof, status, parent_id, budget_currency, advance_currency, start_date, end_date, funding_source, overrun_threshold_pct, created_by, priority)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING id
        """, (payload.name, payload.category, payload.budget_initial_xof, payload.advance_xof, payload.status, payload.parent_id, payload.budget_currency, payload.advance_currency, payload.start_date, payload.end_date, payload.funding_source, payload.overrun_threshold_pct, user["user_id"], payload.priority))
    except Exception:
        # Migration 04 pas encore appliee : repli sur le schema precedent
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
            "start_date":payload.start_date,"end_date":payload.end_date,"funding_source":payload.funding_source,"overrun_threshold_pct":payload.overrun_threshold_pct,"priority":payload.priority}

@app.get("/projects/{project_id}")
def get_project(project_id:int, user=Depends(get_current_user)):
    require_project_access(project_id, user)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id,name,category,budget_initial_xof,advance_xof,remaining_xof,status,parent_id,budget_currency,advance_currency,start_date,end_date,funding_source,priority FROM projects WHERE id=%s", (project_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Not found")
    return {"id":row[0],"name":row[1],"category":row[2],"budget_initial_xof":float(row[3] or 0),"advance_xof":float(row[4] or 0),"remaining_xof":float(row[5] or 0),"status":row[6],"parent_id":row[7],"budget_currency":row[8],"advance_currency":row[9],"start_date":str(row[10]) if row[10] else None,"end_date":str(row[11]) if row[11] else None,"funding_source":row[12],"priority":row[13]}

@app.put("/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id:int, payload: ProjectCreate, user=Depends(get_current_user)):
    require_project_access(project_id, user)
    security_check(payload.name)
    if payload.category:
        security_check(payload.category)
    try:
        validate_advance(payload.budget_initial_xof, payload.advance_xof)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    conn = get_conn()
    try:
        _check_project_name_unique(conn, payload.name, exclude_id=project_id)
        _check_project_parent(conn, payload.parent_id, project_id=project_id)
    except HTTPException:
        conn.close(); raise
    cur = conn.cursor()
    try:
        cur.execute("""
            UPDATE projects SET name=%s, category=%s, budget_initial_xof=%s, advance_xof=%s, status=%s, parent_id=%s, budget_currency=%s, advance_currency=%s, start_date=%s, end_date=%s, funding_source=%s, overrun_threshold_pct=%s, priority=%s WHERE id=%s
        """, (payload.name, payload.category, payload.budget_initial_xof, payload.advance_xof, payload.status, payload.parent_id, payload.budget_currency, payload.advance_currency, payload.start_date, payload.end_date, payload.funding_source, payload.overrun_threshold_pct, payload.priority, project_id))
    except Exception:
        cur.execute("""
            UPDATE projects SET name=%s, category=%s, budget_initial_xof=%s, advance_xof=%s, status=%s, parent_id=%s, budget_currency=%s, advance_currency=%s, start_date=%s, end_date=%s, funding_source=%s WHERE id=%s
        """, (payload.name, payload.category, payload.budget_initial_xof, payload.advance_xof, payload.status, payload.parent_id, payload.budget_currency, payload.advance_currency, payload.start_date, payload.end_date, payload.funding_source, project_id))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(404, "Not found")
    conn.commit()
    conn.close()
    return {"id":project_id,"name":payload.name,"category":payload.category,"budget_initial_xof":float(payload.budget_initial_xof),"advance_xof":float(payload.advance_xof),"remaining_xof":float(payload.budget_initial_xof - payload.advance_xof),"status":payload.status,"parent_id":payload.parent_id,"budget_currency":payload.budget_currency,"advance_currency":payload.advance_currency,"start_date":payload.start_date,"end_date":payload.end_date,"funding_source":payload.funding_source,"overrun_threshold_pct":payload.overrun_threshold_pct,"priority":payload.priority}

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
    committed = False
    try:
        archived = []
        for pid in ids:
            # Aucun continue sur erreur : une erreur dans une transaction
            # partiellement ecrites rendrait le commit() suivant un commit partiel.
            _archive_or_restore_project(conn, pid, archived_flag, payload)
            archived.append(pid)
        conn.commit()
        committed = True
        return {"archived": archived, "is_archived": archived_flag}
    except HTTPException:
        _rollback_and_close(conn); raise
    except Exception:
        _rollback_and_close(conn)
        raise HTTPException(status_code=500, detail="bulk_archive_failed")
    finally:
        if committed:
            _close_quietly(conn)

def _all_projects(conn):
    try:
        c = conn.cursor()
        c.execute("SELECT id, parent_id, is_archived, archived_batch FROM projects")
        return [{"id": r[0], "parent_id": r[1], "is_archived": bool(r[2]), "archived_batch": r[3]} for r in c.fetchall()]
    except Exception:
        c = conn.cursor()
        c.execute("SELECT id, parent_id, is_archived FROM projects")
        return [{"id": r[0], "parent_id": r[1], "is_archived": bool(r[2]), "archived_batch": None} for r in c.fetchall()]

def _archive_or_restore_project(conn, project_id, flag, payload=None):
    """Archivage en cascade avec lot ; restauration limitée au lot,
    avec détachement des enfants dont le parent reste archivé."""
    projects = _all_projects(conn)
    root = next((x for x in projects if x["id"] == project_id), None)
    if root is None:
        raise HTTPException(404, "Not found")
    cur = conn.cursor()
    if flag:
        plan = plan_archive(projects, project_id)
        batch = str(uuid.uuid4())
        for proj in plan["archive"]:
            # Un seul UPDATE : le repli simplifie echouerait dans une transaction avortee.
            cur.execute("UPDATE projects SET is_archived=TRUE, archived_batch=%s WHERE id=%s", (batch, proj["id"]))
        return {"id": project_id, "is_archived": True, "batch": batch, "archived_ids": [x["id"] for x in plan["archive"]]}
    # Restauration
    plan = plan_restore(projects, project_id)
    if not plan["restore"]:
        raise HTTPException(404, "Not found")
    batch = root.get("archived_batch")
    # Si un parent reste archivé, l'enfant restauré devient indépendant.
    for proj in plan["restore"]:
        new_parent = restore_child_parent(projects, proj["id"]) if proj["id"] != project_id else proj.get("parent_id")
        cur.execute("UPDATE projects SET is_archived=FALSE, archived_batch=NULL, parent_id=%s WHERE id=%s", (new_parent, proj["id"]))
    return {"id": project_id, "is_archived": False, "batch": batch, "restored_ids": [x["id"] for x in plan["restore"]]}

@app.post("/projects/{project_id}/archive")
def archive_project(project_id:int, payload: dict | None = None, user=Depends(get_current_user)):
    require_project_access(project_id, user)
    flag = True
    if payload and "archived" in payload:
        flag = bool(payload["archived"])
    conn = get_conn()
    committed = False
    try:
        if not flag:
            _check_restore_ancestors_exceed(conn, project_id, payload or {})
        result = _archive_or_restore_project(conn, project_id, flag, payload)
        conn.commit()
        committed = True
        return result
    except HTTPException:
        _rollback_and_close(conn); raise
    except Exception:
        _rollback_and_close(conn)
        raise HTTPException(500, "Archive/restore failed")
    finally:
        if committed:
            _close_quietly(conn)

def _subtree_consumed(conn, root_id, projects):
    """Consommé de tout le sous-arbre (ancêtre inclus), archivées exclues."""
    ids = [root_id] + [d["id"] for d in descendants(projects, root_id)]
    txs = []
    for pid in ids:
        txs.extend(_project_transactions(conn, pid))
    return compute_consumed(txs)["consumed"]

def _check_restore_ancestors_exceed(conn, project_id, payload):
    """Tous les ancêtres sont contrôlés avant écriture, fail-closed.

    Pour chaque ancêtre dont le budget serait dépassé après restauration,
    une approbation journalisée, vérifiée côté serveur, est requise
    (référence : l'ancêtre). Toute erreur base de données -> 500, jamais
    de restauration implicite."""
    projects = _all_projects(conn)
    chain = []
    current = next((x for x in projects if x["id"] == project_id), None)
    while current and current.get("parent_id") is not None:
        parent = next((x for x in projects if x["id"] == current["parent_id"]), None)
        if parent is None:
            break
        chain.append(parent)
        current = parent
    if not chain:
        return
    # Consommé actuel de chaque ancêtre (sous-arbre entier, avant restauration)
    for ancestor in chain:
        budget = None
        try:
            c = conn.cursor()
            c.execute("SELECT budget_initial_xof FROM projects WHERE id=%s", (ancestor["id"],))
            row = c.fetchone()
            budget = float(row[0] or 0) if row else None
        except Exception:
            raise HTTPException(status_code=500, detail="restore_check_failed")
        if not budget:
            continue
        # Consommé après restauration = sous-arbre de l'ancêtre, avec les
        # projets du lot restauré comptabilisés (on simule via is_archived=False
        # pour la racine restaurée et ses descendants du lot).
        plan = plan_restore(projects, project_id)
        restored_ids = {x["id"] for x in plan["restore"]}
        try:
            ids = [ancestor["id"]] + [d["id"] for d in descendants(projects, ancestor["id"])]
            txs = []
            for pid in ids:
                for tx in _project_transactions(conn, pid):
                    if pid in restored_ids and tx.get("is_archived"):
                        tx = dict(tx, is_archived=False)
                    txs.append(tx)
            rate = usage_rate(compute_consumed(txs)["consumed"], budget)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=500, detail="restore_check_failed")
        if needs_approval(rate):
            approvals = payload.get("approval_ids") if isinstance(payload, dict) else None
            aid = None
            if isinstance(approvals, dict):
                aid = approvals.get(str(ancestor["id"])) or approvals.get(ancestor["id"])
            if aid is None and isinstance(payload, dict):
                aid = payload.get("approval_id")
            _require_overrun_approval(conn, ancestor["id"], rate, aid, operation_fingerprint({"op": "restore", "project_id": project_id, "ancestor_id": ancestor["id"]}))

def _mask_number(value):
    """Masque un numéro : seuls les 4 derniers chiffres sont affichés."""
    if not value:
        return None
    digits = ''.join(ch for ch in str(value) if ch.isdigit())
    return f"•••• {digits[-4:]}" if len(digits) > 4 else "••••"


def _payment_method_dict(row):
    return {"id": row[0], "name": row[1], "bank_name": row[2],
            "account_number": _mask_number(row[3]), "card_number": _mask_number(row[4])}


@app.get("/payment_methods")
def list_payment_methods(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, bank_name, account_number, card_number FROM payment_methods ORDER BY id")
    except Exception:
        conn.rollback()
        cur.execute("SELECT id, name FROM payment_methods ORDER BY id")
        rows = [(r[0], r[1], None, None, None) for r in cur.fetchall()]
    else:
        rows = cur.fetchall()
    conn.close()
    return [_payment_method_dict(r) for r in rows]


@app.post("/payment_methods", status_code=201)
def create_payment_method(payload: dict, user=Depends(get_current_user)):
    name = str(payload.get("name") or "").strip()
    if not name or len(name) > 100:
        raise HTTPException(status_code=422, detail="name requis (1 à 100 caractères)")
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO payment_methods (name, bank_name, account_number, card_number) VALUES (%s,%s,%s,%s) RETURNING id",
                    (name, payload.get("bank_name") or None, payload.get("account_number") or None, payload.get("card_number") or None))
        new_id = cur.fetchone()[0]
        conn.commit()
    except Exception:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=409, detail="Moyen de paiement déjà existant ou invalide")
    conn.close()
    return {"id": new_id, "name": name, "bank_name": payload.get("bank_name") or None,
            "account_number": _mask_number(payload.get("account_number")), "card_number": _mask_number(payload.get("card_number"))}


@app.put("/payment_methods/{method_id}")
def update_payment_method(method_id: int, payload: dict, user=Depends(get_current_user)):
    name = str(payload.get("name") or "").strip()
    if not name or len(name) > 100:
        raise HTTPException(status_code=422, detail="name requis (1 à 100 caractères)")
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE payment_methods SET name=%s, bank_name=%s, account_number=%s, card_number=%s WHERE id=%s RETURNING id, name, bank_name, account_number, card_number",
                    (name, payload.get("bank_name") or None, payload.get("account_number") or None, payload.get("card_number") or None, method_id))
        row = cur.fetchone()
        conn.commit()
    except Exception:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=409, detail="Moyen de paiement invalide ou déjà existant")
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Moyen de paiement introuvable")
    return _payment_method_dict(row)


@app.delete("/payment_methods/{method_id}", status_code=204)
def delete_payment_method(method_id: int, user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM transactions WHERE payment_method_id=%s", (method_id,))
    if cur.fetchone()[0]:
        conn.close()
        raise HTTPException(status_code=409, detail="Moyen de paiement utilisé par des transactions")
    cur.execute("DELETE FROM payment_methods WHERE id=%s", (method_id,))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Moyen de paiement introuvable")
    conn.commit(); conn.close()
    return Response(status_code=204)

def _payee_display_name(row):
    if row[4]:
        return row[4]
    parts = [x for x in (row[2], row[3]) if x]
    return " ".join(parts) if parts else (row[1] or "")


def _payee_dict(row):
    return {"id": row[0], "name": _payee_display_name(row), "first_name": row[2],
            "last_name": row[3], "company": row[4], "type": row[5],
            "phone": row[6], "email": row[7], "address": row[8],
            "account_number": _mask_number(row[9]), "iban": _mask_number(row[10]),
            "swift": row[11], "mobile_money": _mask_number(row[12])}


def _validate_payee_payload(payload):
    first = str(payload.get("first_name") or "").strip()
    last = str(payload.get("last_name") or "").strip()
    company = str(payload.get("company") or "").strip() or None
    name = str(payload.get("name") or "").strip()
    if not first and not company and not name:
        raise HTTPException(status_code=422, detail="first_name, company ou name requis")
    email = str(payload.get("email") or "").strip() or None
    if email and "@" not in email:
        raise HTTPException(status_code=422, detail="email invalide")
    ptype = str(payload.get("type") or "personne")
    if ptype not in ("personne", "entreprise", "organisme"):
        raise HTTPException(status_code=422, detail="type invalide : personne, entreprise ou organisme")
    display = company or " ".join(x for x in (first, last) if x) or name
    return {"name": display, "first_name": first or None, "last_name": last or None,
            "company": company, "type": ptype,
            "phone": str(payload.get("phone") or "").strip() or None,
            "email": email, "address": str(payload.get("address") or "").strip() or None,
            "account_number": str(payload.get("account_number") or "").strip() or None,
            "iban": str(payload.get("iban") or "").strip() or None,
            "swift": str(payload.get("swift") or "").strip() or None,
            "mobile_money": str(payload.get("mobile_money") or "").strip() or None}


@app.get("/payees")
def list_payees(user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, first_name, last_name, company, type, phone, email, address, account_number, iban, swift, mobile_money FROM payees ORDER BY id")
        rows = cur.fetchall()
    except Exception:
        conn.rollback()
        cur.execute("SELECT id, name, iban, swift, mobile_money FROM payees ORDER BY id")
        rows = [(r[0], r[1], r[1], None, None, "personne", None, None, None, None, r[2], r[3], r[4]) for r in cur.fetchall()]
    conn.close()
    return [_payee_dict(r) for r in rows]


@app.post("/payees", status_code=201)
def create_payee(payload: dict, user=Depends(get_current_user)):
    data = _validate_payee_payload(payload)
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO payees (name, first_name, last_name, company, type, phone, email, address, account_number, iban, swift, mobile_money) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id, name, first_name, last_name, company, type, phone, email, address, account_number, iban, swift, mobile_money",
                    (data["name"], data["first_name"], data["last_name"], data["company"], data["type"], data["phone"], data["email"], data["address"], data["account_number"], data["iban"], data["swift"], data["mobile_money"]))
        row = cur.fetchone(); conn.commit()
    except HTTPException:
        conn.rollback(); conn.close(); raise
    except Exception:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=500, detail="payee_failed")
    conn.close()
    return _payee_dict(row)


@app.put("/payees/{payee_id}")
def update_payee(payee_id: int, payload: dict, user=Depends(get_current_user)):
    data = _validate_payee_payload(payload)
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE payees SET name=%s, first_name=%s, last_name=%s, company=%s, type=%s, phone=%s, email=%s, address=%s, account_number=%s, iban=%s, swift=%s, mobile_money=%s WHERE id=%s RETURNING id, name, first_name, last_name, company, type, phone, email, address, account_number, iban, swift, mobile_money",
                    (data["name"], data["first_name"], data["last_name"], data["company"], data["type"], data["phone"], data["email"], data["address"], data["account_number"], data["iban"], data["swift"], data["mobile_money"], payee_id))
        row = cur.fetchone(); conn.commit()
    except HTTPException:
        conn.rollback(); conn.close(); raise
    except Exception:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=500, detail="payee_failed")
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Contrepartie introuvable")
    return _payee_dict(row)


@app.delete("/payees/{payee_id}", status_code=204)
def delete_payee(payee_id: int, user=Depends(get_current_user)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM transactions WHERE payee_id=%s", (payee_id,))
    if cur.fetchone()[0]:
        conn.close()
        raise HTTPException(status_code=409, detail="Contrepartie utilisée par des transactions")
    cur.execute("DELETE FROM payees WHERE id=%s", (payee_id,))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Contrepartie introuvable")
    conn.commit(); conn.close()
    return Response(status_code=204)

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
    security_check(payload.description)
    if payload.tags:
        for tag in payload.tags:
            security_check(str(tag))
    conn = get_conn()
    committed = False
    try:
        cur = conn.cursor()
        # Ligne transaction verrouillee et relue : toute erreur de lecture
        # (psycopg2 ou non) fait echouer la route (500, rollback + close),
        # jamais un traitement comme une transaction nouvelle.
        cur.execute("SELECT project_id, amount_original, currency_original, amount_xof, transaction_date, "
                    "exchange_rate_used, is_advance, advance_id, is_archived, former_project_id "
                    "FROM transactions WHERE id=%s FOR UPDATE", (tid,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, "Not found")
        existing = {"project_id": row[0], "amount_original": float(row[1]),
                    "currency_original": row[2], "amount_xof": float(row[3]),
                    "transaction_date": str(row[4]),
                    "exchange_rate_used": float(row[5]) if row[5] is not None else None,
                    "is_advance": bool(row[6]), "advance_id": row[7],
                    "is_archived": bool(row[8]), "former_project_id": row[9]}
        # Acces cible ET source (si deplacement) : la source est connue
        # uniquement apres verrouillage de la ligne.
        require_project_access(payload.project_id, user)
        if existing["project_id"] is not None and existing["project_id"] != payload.project_id:
            require_project_access(existing["project_id"], user)
        funding_source = payload.funding_source
        if not funding_source:
            cur.execute("SELECT funding_source FROM projects WHERE id=%s", (payload.project_id,))
            _frow = cur.fetchone()
            funding_source = _frow[0] if _frow else None
        # Freeze historique : montant, devise, taux et date conservés par défaut.
        if payload.exchange_rate is not None:
            frozen = freeze_on_edit(existing, {"amount_original": float(payload.amount_xof), "currency_original": payload.currency.upper(), "transaction_date": payload.transaction_date, "exchange_rate": payload.exchange_rate})
        elif existing["amount_original"] != float(payload.amount_xof) or existing["currency_original"] != payload.currency.upper():
            rate, _warn = _resolve_rate(conn, payload.currency.upper(), payload.transaction_date)
            if rate is None:
                raise HTTPException(status_code=422, detail="Taux indisponible")
            frozen = freeze_on_edit(existing, {"amount_original": float(payload.amount_xof), "currency_original": payload.currency.upper(), "transaction_date": payload.transaction_date, "resolved_rate": rate})
        else:
            frozen = freeze_on_edit(existing, {"amount_original": float(payload.amount_xof), "currency_original": payload.currency.upper(), "transaction_date": payload.transaction_date})
        amount_original, currency = frozen["amount_original"], frozen["currency_original"]
        if frozen["amount_xof"] is not None:
            from budget_rules import round_franc as _round_franc_edit
            amount_xof = _round_franc_edit(frozen["amount_xof"]) if frozen.get("rate_source") in ("bank", "updated") else frozen["amount_xof"]
        else:
            from budget_rules import round_franc as _round_franc_edit
            amount_xof = _round_franc_edit(amount_original * (frozen["exchange_rate_used"] or 1.0))
        # Validation sur l'etat verrouille : source et cible verrouillees
        # dans l'ordre global croissant (_lock_project_chain), archivage
        # reel de la ligne pris en compte, sans double comptage (exclude).
        _validate_budget_chain(conn, payload.project_id,
                               {"id": "__new__", "project_id": payload.project_id, "amount_xof": amount_xof,
                                "is_advance": payload.is_advance, "advance_id": payload.advance_id, "is_archived": existing["is_archived"],
                                "description": payload.description},
                               approval_id=payload.approval_id, comment=payload.comment, exclude_tx_id=tid,
                               fingerprint=_tx_fingerprint(payload, "update", tid),
                               source_id=existing["project_id"])
        # Un seul UPDATE, sans repli : apres une erreur psycopg2 la
        # transaction est avortee et un second UPDATE echouerait aussi.
        # Le except externe fait rollback + close.
        cur.execute("""UPDATE transactions SET project_id=%s, description=%s, amount_original=%s, currency_original=%s, amount_xof=%s, transaction_date=%s, tags=%s, transaction_type=%s, recurrence_frequency=%s, payment_method_id=%s, payee_id=%s, funding_source=%s, is_advance=%s, advance_id=%s, exchange_rate_used=%s WHERE id=%s""",
                    (payload.project_id, payload.description, amount_original, currency, amount_xof, frozen["transaction_date"], payload.tags, payload.transaction_type, payload.recurrence_frequency, payload.payment_method_id, payload.payee_id, funding_source, payload.is_advance, payload.advance_id, frozen["exchange_rate_used"], tid))
        if cur.rowcount == 0:
            raise HTTPException(404, "Not found")
        conn.commit()
        committed = True
    except HTTPException:
        _rollback_and_close(conn); raise
    except Exception:
        _rollback_and_close(conn)
        raise HTTPException(status_code=500, detail="transaction_update_failed")
    finally:
        if committed:
            _close_quietly(conn)
    return {"id":tid, "project_id":payload.project_id, "description":payload.description, "amount_original":amount_original, "currency_original":currency, "amount_xof":amount_xof, "transaction_date":frozen["transaction_date"], "tags":payload.tags, "transaction_type":payload.transaction_type, "recurrence_frequency":payload.recurrence_frequency, "payment_method_id":payload.payment_method_id, "payee_id":payload.payee_id, "funding_source":funding_source, "is_advance":payload.is_advance, "advance_id":payload.advance_id, "exchange_rate_used":frozen["exchange_rate_used"], "rate_source":frozen.get("rate_source")}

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
    cur.execute("SELECT project_id, is_archived, former_project_id FROM transactions WHERE id=%s", (tid,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Not found")
    old_project_id, was_archived, former = row
    flag = True
    if payload and "archived" in payload:
        flag = bool(payload["archived"])
    if flag:
        if old_project_id is not None:
            require_project_access(old_project_id, user)
        cur.execute("UPDATE transactions SET is_archived=TRUE WHERE id=%s", (tid,))
        conn.commit(); conn.close()
        return {"id":tid, "is_archived":True}
    # Restauration : si le projet d'origine est archivé, la transaction
    # devient flottante (project_id NULL) jusqu'a rattachement explicite.
    if old_project_id is not None:
        require_project_access(old_project_id, user)
        try:
            cur.execute("SELECT is_archived FROM projects WHERE id=%s", (old_project_id,))
            prow = cur.fetchone()
            parent_archived = bool(prow[0]) if prow else False
        except Exception:
            parent_archived = False
        if parent_archived:
            try:
                cur.execute("UPDATE transactions SET is_archived=FALSE, project_id=NULL, former_project_id=%s WHERE id=%s", (old_project_id, tid))
            except Exception:
                cur.execute("UPDATE transactions SET is_archived=FALSE, project_id=NULL WHERE id=%s", (tid,))
            conn.commit(); conn.close()
            return {"id":tid, "is_archived":False, "floating":True, "former_project_id":old_project_id}
    try:
        cur.execute("UPDATE transactions SET is_archived=FALSE WHERE id=%s", (tid,))
    except Exception:
        cur.execute("UPDATE transactions SET is_archived=FALSE WHERE id=%s", (tid,))
    conn.commit(); conn.close()
    return {"id":tid, "is_archived":False}

def _reattach_fingerprint(tid, target_id, tx):
    """Empreinte de l'operation de rattachement EXACTE : cible, source et
    tous les champs qui affectent le consomme (montant, avance, detail lie,
    archivage) ou l'etat de rattachement (former_project_id). Une decision
    emise pour un autre etat ne doit pas etre consommable."""
    return operation_fingerprint({
        "op": "reattach", "tid": tid, "project_id": target_id,
        "source_project_id": tx["project_id"], "amount_xof": float(tx["amount_xof"]),
        "is_advance": bool(tx["is_advance"]), "advance_id": tx["advance_id"],
        "is_archived": bool(tx["is_archived"]), "former_project_id": tx["former_project_id"],
    })


@app.post("/transactions/{tid}/reattach")
def reattach_transaction(tid:int, payload: dict, user=Depends(get_current_user)):
    """Rattachement explicite d'une transaction flottante. Si le nouveau
    consommé dépasse 100 % du budget cible, même circuit d'approbation
    qu'une dépense en dépassement.

    Contrat transactionnel : la ligne transaction est lue SOUS verrou
    (FOR UPDATE) avant tout controle, de sorte que validation, empreinte
    et ecriture portent sur le meme etat. Aucun repli d'ecriture : toute
    exception (controle ou ecriture) provoque rollback + fermeture, sans
    commit ; la consommation de la decision, dans la meme transaction,
    est annulee avec l'ecriture."""
    target_id = payload.get("project_id")
    if not target_id:
        raise HTTPException(400, "project_id required")
    conn = get_conn()
    committed = False
    try:
        cur = conn.cursor()
        cur.execute("SELECT project_id, amount_xof, is_advance, advance_id, is_archived, former_project_id "
                    "FROM transactions WHERE id=%s FOR UPDATE", (tid,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, "Not found")
        tx = {"project_id": row[0], "amount_xof": row[1], "is_advance": row[2],
              "advance_id": row[3], "is_archived": row[4], "former_project_id": row[5]}
        # Acces cible et source (si la transaction est rattachee) ; une
        # transaction flottante (project_id NULL) n'a pas de source.
        require_project_access(target_id, user)
        if tx["project_id"] is not None and tx["project_id"] != target_id:
            require_project_access(tx["project_id"], user)
        if tx["is_archived"]:
            raise HTTPException(status_code=409, detail="transaction_archived: désarchiver avant rattachement")
        _validate_budget_chain(conn, target_id,
                               {"id": "__reattach__", "project_id": target_id, "amount_xof": float(tx["amount_xof"]),
                                "is_advance": bool(tx["is_advance"]), "advance_id": tx["advance_id"], "is_archived": bool(tx["is_archived"])},
                               approval_id=payload.get("approval_id") if isinstance(payload, dict) else None,
                               approval_ids=payload.get("approval_ids") if isinstance(payload, dict) else None,
                               comment=payload.get("comment") if isinstance(payload, dict) else None,
                               fingerprint=_reattach_fingerprint(tid, target_id, tx),
                               source_id=tx["project_id"])
        cur.execute("UPDATE transactions SET project_id=%s, former_project_id=NULL WHERE id=%s", (target_id, tid))
        if cur.rowcount != 1:
            raise HTTPException(404, "Not found")
        conn.commit()
        committed = True
        return {"id": tid, "project_id": target_id, "floating": False}
    except HTTPException:
        _rollback_and_close(conn); raise
    except Exception:
        _rollback_and_close(conn)
        raise HTTPException(status_code=500, detail="reattach_failed")
    finally:
        if committed:
            _close_quietly(conn)

@app.post("/approvals", status_code=201)
def request_approval(payload: dict, user=Depends(get_current_user)):
    """Demande de validation d'une operation en depassement (>100 %).
    La decision est journalisee separement ; rien n'est ecrit ici."""
    project_id = payload.get("project_id")
    amount_xof = payload.get("amount_xof")
    if not project_id or amount_xof is None:
        raise HTTPException(400, "project_id et amount_xof requis")
    require_project_access(project_id, user)
    operation = payload.get("operation") if isinstance(payload.get("operation"), dict) else {}
    if operation.get("op") == "reattach":
        # Empreinte derivee cote serveur depuis l'etat reel de la
        # transaction : les champs declares par le client sont ignores.
        # La consommation recalcule la meme empreinte sous verrou ; toute
        # decision emise pour un autre etat est rejetee (decision perimee).
        tid = operation.get("tid")
        if not isinstance(tid, int):
            raise HTTPException(400, "tid requis pour une demande de rattachement")
        _conn = get_conn()
        try:
            _cur = _conn.cursor()
            _cur.execute("SELECT project_id, amount_xof, is_advance, advance_id, is_archived, former_project_id FROM transactions WHERE id=%s", (tid,))
            _row = _cur.fetchone()
        finally:
            _close_quietly(_conn)
        if not _row:
            raise HTTPException(404, "Transaction not found")
        _tx = {"project_id": _row[0], "amount_xof": _row[1], "is_advance": _row[2],
               "advance_id": _row[3], "is_archived": _row[4], "former_project_id": _row[5]}
        if _tx["project_id"] is not None and _tx["project_id"] != project_id:
            require_project_access(_tx["project_id"], user)
        if _tx["is_archived"]:
            raise HTTPException(status_code=409, detail="transaction_archived: désarchiver avant rattachement")
        amount_xof = float(_tx["amount_xof"])
        fingerprint = _reattach_fingerprint(tid, project_id, _tx)
    else:
        # Empreinte calculee par le serveur a partir de l'operation declaree ;
        # la consommation la recalcule a partir de l'operation reellement ecrite.
        if not operation:
            operation = {"op": "create", "project_id": project_id, "amount_original": float(amount_xof)}
        fingerprint = operation_fingerprint(operation)
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute("INSERT INTO approvals (project_id, amount_xof, requested_by, status, reason, operation_fingerprint) VALUES (%s,%s,%s,'pending',%s,%s) RETURNING id",
                  (project_id, float(amount_xof), user["user_id"], payload.get("comment"), fingerprint))
        approval_id = c.fetchone()[0]
        conn.commit()
    except HTTPException:
        conn.close(); raise
    except Exception:
        conn.close()
        raise HTTPException(status_code=500, detail="approval_request_failed")
    conn.close()
    return {"id": approval_id, "project_id": project_id, "amount_xof": float(amount_xof), "status": "pending", "operation_fingerprint": fingerprint}

@app.post("/approvals/{approval_id}/decide")
def decide_approval(approval_id: int, payload: dict, user=Depends(get_current_user)):
    """Decision journalisee par l'utilisateur authentifie. Seuls les
    approbateurs reels (admin / responsable selon creation) decident."""
    decision = payload.get("decision")
    if decision not in ("approve", "reject"):
        raise HTTPException(400, "decision doit etre approve ou reject")
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute("SELECT project_id, status FROM approvals WHERE id=%s FOR UPDATE", (approval_id,))
        row = c.fetchone()
        if not row:
            conn.close(); raise HTTPException(404, "Approval not found")
        project_id, status = row
        if status != "pending":
            conn.close(); raise HTTPException(409, "Decision deja enregistree")
        eligible = _eligible_approvers(conn, project_id)
        if user["user_id"] not in eligible:
            conn.close(); raise HTTPException(status_code=403, detail="not an eligible approver")
        new_status = "approved" if decision == "approve" else "rejected"
        c.execute("UPDATE approvals SET status=%s, approved_by=%s WHERE id=%s AND status='pending'", (new_status, user["user_id"], approval_id))
        if c.rowcount == 0:
            conn.close(); raise HTTPException(409, "Decision deja enregistree")
        conn.commit()
    except HTTPException:
        conn.close(); raise
    except Exception:
        conn.close()
        raise HTTPException(status_code=500, detail="approval_decision_failed")
    conn.close()
    return {"id": approval_id, "project_id": project_id, "status": new_status, "approved_by": user["user_id"]}

@app.get("/settings/overrun-threshold")
def get_overrun_threshold(user=Depends(get_current_user)):
    try:
        value = _global_threshold(get_conn())
    except Exception:
        raise HTTPException(status_code=500, detail="threshold_read_failed")
    return {"threshold_pct": value if value is not None else 10.0, "default": 10.0}

@app.put("/settings/overrun-threshold")
def set_overrun_threshold(payload: dict, user=Depends(get_current_user)):
    """Modification du seuil global, reservee aux administrateurs."""
    try:
        if not _is_admin(get_conn(), user["user_id"]):
            raise HTTPException(status_code=403, detail="admin required")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="admin_check_failed")
    threshold = payload.get("threshold_pct")
    if threshold is None or not isinstance(threshold, (int, float)) or not 0 <= float(threshold) <= 100:
        raise HTTPException(422, "threshold_pct doit etre entre 0 et 100")
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute("INSERT INTO app_settings(key, value) VALUES ('overrun_threshold_pct', %s) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value", (str(float(threshold)),))
        conn.commit()
    except Exception:
        conn.close()
        raise HTTPException(status_code=500, detail="threshold_update_failed")
    conn.close()
    return {"threshold_pct": float(threshold)}

@app.get("/reports/summary")
def summary(user=Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(SUM(budget_initial_xof),0) FROM projects p JOIN project_members pm ON pm.project_id=p.id WHERE pm.user_id=%s", (user["user_id"],))
        total_budget = cur.fetchone()[0]
        cur.execute("SELECT t.project_id, t.amount_xof, t.is_advance, t.advance_id, t.is_archived FROM transactions t JOIN projects p ON p.id=t.project_id JOIN project_members pm ON pm.project_id=p.id WHERE pm.user_id=%s", (user["user_id"],))
        txs = [{"project_id": r[0], "amount_xof": float(r[1] or 0), "is_advance": bool(r[2]), "advance_id": r[3], "is_archived": bool(r[4])} for r in cur.fetchall()]
        total_spent = compute_consumed(txs)["consumed"]
    except Exception:
        # Repli si la migration 04 n'est pas appliquee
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
    try:
        cur = conn.cursor()
        cur.execute("SELECT p.id, p.name, p.budget_initial_xof, p.overrun_threshold_pct FROM projects p JOIN project_members pm ON pm.project_id=p.id WHERE pm.user_id=%s", (user["user_id"],))
        projects = [{"id": r[0], "name": r[1], "budget_initial_xof": float(r[2] or 0), "overrun_threshold_pct": float(r[3]) if r[3] is not None else None} for r in cur.fetchall()]
        cur.execute("SELECT t.project_id, t.amount_xof, t.is_advance, t.advance_id, t.is_archived FROM transactions t JOIN projects p ON p.id=t.project_id JOIN project_members pm ON pm.project_id=p.id WHERE pm.user_id=%s", (user["user_id"],))
        txs = [{"project_id": r[0], "amount_xof": float(r[1] or 0), "is_advance": bool(r[2]), "advance_id": r[3], "is_archived": bool(r[4])} for r in cur.fetchall()]
        global_threshold = _global_threshold(conn)
    except Exception:
        conn.close()
        return {"alerts": []}
    conn.close()
    alerts = []
    for proj in projects:
        if not proj["budget_initial_xof"]:
            continue
        spent = compute_consumed(txs, project_id=proj["id"])["consumed"]
        rate = usage_rate(spent, proj["budget_initial_xof"])
        threshold = effective_overrun_threshold(proj, global_threshold)
        level = alert_level(rate, threshold)
        if level:
            alerts.append({"project_id":proj["id"], "name":proj["name"], "budget":proj["budget_initial_xof"],
                           "spent":spent, "pct":round(rate, 1), "level":level, "threshold_pct":threshold,
                           "message": f"Depassement de {round(rate-100,1)} points (seuil {threshold} %)" if level == "overrun" else f"Budget proche limite: {round(rate,1)}% utilise"})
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

def _minio_client():
    return Minio(os.getenv('MINIO_ENDPOINT', 'minio:9000'),
                 access_key=os.getenv('MINIO_ACCESS_KEY', 'minioadmin'),
                 secret_key=os.getenv('MINIO_SECRET_KEY', 'minioadmin'), secure=False)


def _validate_upload(file):
    allowed_mimes = {'application/pdf', 'image/jpeg', 'image/png', 'image/jpg', 'text/plain'}
    if file.content_type not in allowed_mimes:
        raise HTTPException(status_code=400, detail="Unsupported file type")
    filename = os.path.basename(file.filename or '')
    safe_name = re.sub(r'[^a-zA-Z0-9._-]', '_', filename) or 'file'
    file.file.seek(0, os.SEEK_END)
    size = file.file.tell()
    file.file.seek(0)
    if size > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large")
    return filename, safe_name, size


def _store_object(client, bucket, key, file, size):
    try:
        client.make_bucket(bucket)
    except S3Error:
        pass
    client.put_object(bucket, key, file, length=size, part_size=10 * 1024 * 1024)


def _document_row(conn, doc_id):
    cur = conn.cursor()
    cur.execute("SELECT id, transaction_id, project_id, file_url, mime_type, filename, storage_key FROM documents WHERE id=%s", (doc_id,))
    return cur.fetchone()


def _check_document_access(conn, row, user):
    """Le document appartient à une transaction (via son projet) ou à un projet."""
    if row[1] is not None:
        cur = conn.cursor()
        cur.execute("SELECT project_id FROM transactions WHERE id=%s", (row[1],))
        tx = cur.fetchone()
        if not tx:
            raise HTTPException(status_code=404, detail="Transaction not found")
        require_project_access(tx[0], user)
    elif row[2] is not None:
        require_project_access(row[2], user)
    else:
        raise HTTPException(status_code=404, detail="Document not found")


def _document_dict(row):
    return {"id": row[0], "transaction_id": row[1], "project_id": row[2],
            "url": row[3], "mime_type": row[4], "filename": row[5] or os.path.basename((row[3] or '').rstrip('/').split('/')[-1] or ''), "storage_key": row[6]}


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
            "INSERT INTO documents(transaction_id, file_url, mime_type, filename, storage_key) VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (tid, file_url, file.content_type, filename, safe_name)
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
    cur.execute("SELECT id, transaction_id, project_id, file_url, mime_type, filename, storage_key FROM documents WHERE transaction_id=%s", (tid,))
    docs = [_document_dict(r) for r in cur.fetchall()]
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
            "INSERT INTO documents(project_id, file_url, mime_type, filename, storage_key) VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (pid, file_url, file.content_type, filename, safe_name)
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
    cur.execute("SELECT id, transaction_id, project_id, file_url, mime_type, filename, storage_key FROM documents WHERE project_id=%s", (pid,))
    docs = [_document_dict(r) for r in cur.fetchall()]
    conn.close()
    return docs


# ------------------------------------------------------------------
# Activités récurrentes : achats et factures (migration 05, préparée).
# Raccordement : chaque enregistrement se lie à UNE dépense existante
# du projet (aucune création monétaire ici, donc aucun contournement
# des règles budgétaires) ; la saisie manuelle est validée avant
# insertion. L'OCR n'est pas disponible : le justificatif reste une
# pièce jointe manuelle via l'endpoint documents existant.
# ------------------------------------------------------------------
def _verify_transaction_belongs(conn, pid, tid):
    cur = conn.cursor()
    cur.execute("SELECT project_id FROM transactions WHERE id=%s", (tid,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, "Transaction not found")
    if row[0] != pid:
        raise HTTPException(403, "Transaction outside project")


def _purchase_row_to_dict(row):
    return {"id": row[0], "project_id": row[1], "transaction_id": row[2],
            "store": row[3], "purchase_date": str(row[4]), "product": row[5],
            "quantity": float(row[6]), "unit": row[7], "price_xof": float(row[8]),
            "unit_price": (float(row[8]) / float(row[6])) if row[6] else None}


@app.post("/projects/{pid}/purchases", status_code=201)
def create_purchase(pid: int, payload: dict, user=Depends(get_current_user)):
    require_project_access(pid, user)
    try:
        purchase = _Purchase(
            store=str(payload.get("store") or ""), purchase_date=_date_cls.fromisoformat(str(payload.get("purchase_date"))),
            product=str(payload.get("product") or ""), quantity=Decimal(str(payload.get("quantity"))),
            unit=str(payload.get("unit") or ""), price_xof=Decimal(str(payload.get("price_xof"))),
            transaction_id=payload.get("transaction_id"))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"purchase invalide : {exc}")
    if not isinstance(purchase.transaction_id, int):
        raise HTTPException(status_code=422, detail="transaction_id requis (dépense existante du projet)")
    conn = get_conn()
    try:
        _verify_transaction_belongs(conn, pid, purchase.transaction_id)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO purchase_items (project_id, transaction_id, store, purchase_date, product_normalized, product_display, quantity, unit, price_xof) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (pid, purchase.transaction_id, purchase.store, purchase.purchase_date,
             purchase.product, str(payload.get("product") or "").strip(), purchase.quantity,
             purchase.unit, purchase.price_xof))
        new_id = cur.fetchone()[0]
        conn.commit()
        return {"id": new_id, "project_id": pid, "transaction_id": purchase.transaction_id,
                "store": purchase.store, "purchase_date": str(purchase.purchase_date),
                "product": purchase.product, "quantity": float(purchase.quantity),
                "unit": purchase.unit, "price_xof": float(purchase.price_xof),
                "unit_price": float(purchase.unit_price)}
    except HTTPException:
        conn.rollback(); conn.close(); raise
    except Exception:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=500, detail="purchase_failed")


@app.get("/projects/{pid}/purchases")
def list_purchases(pid: int, product: str | None = None, store: str | None = None,
                   month: str | None = None, year: int | None = None, user=Depends(get_current_user)):
    require_project_access(pid, user)
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, project_id, transaction_id, store, purchase_date, product_normalized, quantity, unit, price_xof "
                    "FROM purchase_items WHERE project_id=%s ORDER BY purchase_date", (pid,))
        rows = [_purchase_row_to_dict(r) for r in cur.fetchall()]
    finally:
        conn.close()
    month_tuple = None
    if month:
        try:
            y, m = month.split("-"); month_tuple = (int(y), int(m))
        except Exception:
            raise HTTPException(status_code=422, detail="month attendu YYYY-MM")
    purchases = [_Purchase(r["store"], _date_cls.fromisoformat(r["purchase_date"]), r["product"],
                           Decimal(str(r["quantity"])), r["unit"], Decimal(str(r["price_xof"]))) for r in rows]
    # history() renvoie les mêmes objets : filtrer par identité, pas par clé
    # (produit/unité/quantité) qui ne distingue ni la date ni le magasin.
    row_by_purchase = {id(p): r for p, r in zip(purchases, rows)}
    selected = _purchase_history(purchases, product=product, store=store, month=month_tuple, year=year)
    return [row_by_purchase[id(p)] for p in selected]


@app.post("/projects/{pid}/purchases/hints")
def purchase_hints(pid: int, payload: dict, user=Depends(get_current_user)):
    require_project_access(pid, user)
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT store, purchase_date, product_normalized, quantity, unit, price_xof "
                    "FROM purchase_items WHERE project_id=%s", (pid,))
        rows = cur.fetchall()
    finally:
        conn.close()
    purchases = [_Purchase(r[0], r[1], r[2], Decimal(str(r[3])), r[4], Decimal(str(r[5]))) for r in rows]
    wanted = []
    for item in payload.get("wanted") or []:
        try:
            wanted.append((str(item["product"]), Decimal(str(item["quantity"])), str(item["unit"])))
        except Exception:
            raise HTTPException(status_code=422, detail="wanted : product, quantity, unit requis")
    out = []
    for hint in _shopping_list_hints(purchases, wanted):
        cheapest = hint["cheapest"]
        out.append({**hint, "cheapest": None if not cheapest else {
            **cheapest, "observed_on": str(cheapest["observed_on"]),
            "unit_price": float(cheapest["unit_price"]), "price_xof": float(cheapest["price_xof"])}})
    return out


@app.post("/projects/{pid}/bills", status_code=201)
def create_bill(pid: int, payload: dict, user=Depends(get_current_user)):
    require_project_access(pid, user)
    try:
        bill = _Bill(bill_type=_BillType(str(payload.get("bill_type"))),
                     bill_date=_date_cls.fromisoformat(str(payload.get("bill_date"))),
                     amount_xof=Decimal(str(payload.get("amount_xof"))),
                     payment_kind=_PaymentKind(str(payload.get("payment_kind"))),
                     transaction_id=payload.get("transaction_id"),
                     period=payload.get("period") or None,
            payment_method_id=int(payload["payment_method_id"]) if payload.get("payment_method_id") not in (None, "") else None,
            payee_id=int(payload["payee_id"]) if payload.get("payee_id") not in (None, "") else None)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"facture invalide : {exc}")
    if not isinstance(bill.transaction_id, int):
        raise HTTPException(status_code=422, detail="transaction_id requis (dépense existante du projet)")
    conn = get_conn()
    try:
        _verify_transaction_belongs(conn, pid, bill.transaction_id)
        cur = conn.cursor()
        cur.execute("INSERT INTO bills (project_id, transaction_id, bill_type, bill_date, amount_xof, payment_kind, period) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (pid, bill.transaction_id, bill.bill_type.value, bill.bill_date,
                     bill.amount_xof, bill.payment_kind.value, bill.period))
        new_id = cur.fetchone()[0]
        conn.commit()
        return {"id": new_id, "project_id": pid, "transaction_id": bill.transaction_id,
                "bill_type": bill.bill_type.value, "bill_date": str(bill.bill_date),
                "amount_xof": float(bill.amount_xof), "payment_kind": bill.payment_kind.value,
                "period": bill.period}
    except HTTPException:
        conn.rollback(); conn.close(); raise
    except Exception:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=500, detail="bill_failed")


@app.get("/projects/{pid}/bills")
def list_bills(pid: int, user=Depends(get_current_user)):
    require_project_access(pid, user)
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, project_id, transaction_id, bill_type, bill_date, amount_xof, payment_kind, period "
                    "FROM bills WHERE project_id=%s ORDER BY bill_date", (pid,))
        return [{"id": r[0], "project_id": r[1], "transaction_id": r[2], "bill_type": r[3],
                 "bill_date": str(r[4]), "amount_xof": float(r[5]), "payment_kind": r[6], "period": r[7]}
                for r in cur.fetchall()]
    finally:
        conn.close()


# ------------------------------------------------------------------
# Dépenses autonomes (migration 07) : reformulation des achats
# mensuels et des factures, sans projet ni transaction liée. Les
# anciens endpoints /projects/{pid}/purchases et /bills restent en
# place pour compatibilité ; la nouvelle saisie passe par ici.
# ------------------------------------------------------------------
def _expense_row_to_dict(row):
    return {"id": row[0], "label": row[1], "kind": row[2], "category": row[3],
            "subcategory": row[4], "store": row[5], "expense_date": str(row[6]),
            "quantity": float(row[7]) if row[7] is not None else None,
            "unit": row[8], "amount_xof": float(row[9]),
            "payment_kind": row[10], "period": row[11], "payment_method_id": row[12] if len(row) > 12 else None, "payee_id": row[13] if len(row) > 13 else None}


def _row_to_expense(row):
    return _Expense(label=row[1], kind=_ExpenseKind(row[2]), category=row[3],
                    subcategory=row[4], amount_xof=Decimal(str(row[9])),
                    expense_date=_date_cls.fromisoformat(str(row[6])),
                    payment_kind=_ExpensePaymentKind(row[10]), store=row[5] or "",
                    quantity=Decimal(str(row[7])) if row[7] is not None else None,
                    unit=row[8], period=row[11], payment_method_id=row[12] if len(row) > 12 else None, payee_id=row[13] if len(row) > 13 else None)


@app.post("/expenses", status_code=201)
def create_expense(payload: dict, user=Depends(get_current_user)):
    try:
        expense = _Expense(
            label=str(payload.get("label") or ""),
            kind=_ExpenseKind(str(payload.get("kind"))),
            category=str(payload.get("category") or ""),
            subcategory=str(payload.get("subcategory") or ""),
            amount_xof=Decimal(str(payload.get("amount_xof"))),
            expense_date=_date_cls.fromisoformat(str(payload.get("expense_date"))),
            payment_kind=_ExpensePaymentKind(str(payload.get("payment_kind") or "card")),
            store=str(payload.get("store") or ""),
            quantity=Decimal(str(payload["quantity"])) if payload.get("quantity") not in (None, "") else None,
            unit=payload.get("unit") or None,
            period=payload.get("period") or None,
            payment_method_id=int(payload["payment_method_id"]) if payload.get("payment_method_id") not in (None, "") else None,
            payee_id=int(payload["payee_id"]) if payload.get("payee_id") not in (None, "") else None)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"dépense invalide : {exc}")
    conn = get_conn()
    try:
        cur = conn.cursor()
        _pm_name = None
        for _table, _value in (("payment_methods", expense.payment_method_id), ("payees", expense.payee_id)):
            if _value is not None:
                cur.execute(f"SELECT name FROM {_table} WHERE id=%s", (_value,))
                _row = cur.fetchone()
                if not _row:
                    raise HTTPException(status_code=422, detail=f"{_table} introuvable : {_value}")
                if _table == "payment_methods":
                    _pm_name = _row[0] or ""
        if _pm_name:
            _lower = _pm_name.lower()
            if any(k in _lower for k in ("wave", "orange", "mtn", "mobile money")):
                expense = _Expense(**{**expense.__dict__, "payment_kind": _ExpensePaymentKind.MOBILE_MONEY})
            elif "espèces" in _lower or "especes" in _lower:
                expense = _Expense(**{**expense.__dict__, "payment_kind": _ExpensePaymentKind.CASH})
            else:
                expense = _Expense(**{**expense.__dict__, "payment_kind": _ExpensePaymentKind.CARD})
        cur.execute(
            "INSERT INTO expenses (label, kind, category, subcategory, store, expense_date, "
            "quantity, unit, amount_xof, payment_kind, period, payment_method_id, payee_id) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (expense.label, expense.kind.value, expense.category, expense.subcategory,
             expense.store, expense.expense_date, expense.quantity, expense.unit,
             expense.amount_xof, expense.payment_kind.value, expense.period, expense.payment_method_id, expense.payee_id))
        new_id = cur.fetchone()[0]
        conn.commit()
        return {**_expense_row_to_dict((new_id, expense.label, expense.kind.value,
                expense.category, expense.subcategory, expense.store, str(expense.expense_date),
                float(expense.quantity) if expense.quantity is not None else None,
                expense.unit, float(expense.amount_xof), expense.payment_kind.value,
                expense.period, expense.payment_method_id, expense.payee_id)), "unit_price": float(expense.unit_price) if expense.unit_price else None}
    except HTTPException:
        conn.rollback(); conn.close(); raise
    except Exception:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=500, detail="expense_failed")


@app.get("/expenses")
def list_expenses(kind: str | None = None, category: str | None = None,
                  month: str | None = None, year: int | None = None,
                  user=Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, label, kind, category, subcategory, store, expense_date, "
                    "quantity, unit, amount_xof, payment_kind, period, payment_method_id, payee_id "
                    "FROM expenses ORDER BY expense_date")
        rows = cur.fetchall()
    finally:
        conn.close()
    month_tuple = None
    if month:
        try:
            y, m = month.split("-"); month_tuple = (int(y), int(m))
        except Exception:
            raise HTTPException(status_code=422, detail="month attendu YYYY-MM")
    try:
        pairs = [(_row_to_expense(r), _expense_row_to_dict(r)) for r in rows]
        selected = _filter_expenses([p[0] for p in pairs], kind=kind, category=category,
                                    month=month_tuple, year=year)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"filtre invalide : {exc}")
    dict_by_object_id = {id(p[0]): p[1] for p in pairs}
    return [dict_by_object_id[id(e)] for e in selected]


@app.get("/expenses/summary")
def expenses_summary(month: str | None = None, year: int | None = None,
                      user=Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, label, kind, category, subcategory, store, expense_date, "
                    "quantity, unit, amount_xof, payment_kind, period, payment_method_id, payee_id "
                    "FROM expenses ORDER BY expense_date")
        rows = cur.fetchall()
    finally:
        conn.close()
    month_tuple = None
    if month:
        try:
            y, m = month.split("-"); month_tuple = (int(y), int(m))
        except Exception:
            raise HTTPException(status_code=422, detail="month attendu YYYY-MM")
    selected = _filter_expenses([_row_to_expense(r) for r in rows], month=month_tuple, year=year)
    return {"count": len(selected),
            "total_xof": float(sum((e.amount_xof for e in selected), Decimal("0"))),
            "by_kind": {k: float(v) for k, v in _totals_by_kind(selected).items()},
            "by_category": {k: float(v) for k, v in _totals_by_category(selected).items()}}


# ------------------------------------------------------------------
# Gestion des documents : visualisation, téléchargement, remplacement,
# suppression. Toujours authentifiés et bornés à l'accès projet du
# document (transaction ou projet) ; le flux passe par le backend
# (jamais l'URL interne MinIO exposée au navigateur).
# ------------------------------------------------------------------
def _load_document(doc_id, user):
    conn = get_conn()
    try:
        row = _document_row(conn, doc_id)
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        _check_document_access(conn, row, user)
        return row
    finally:
        conn.close()


def _stream_document(doc_id, user, disposition):
    from fastapi.responses import StreamingResponse
    row = _load_document(doc_id, user)
    key = row[6] or (row[3].split('/documents/', 1)[-1] if '/documents/' in row[3] else None)
    if not key:
        raise HTTPException(status_code=500, detail="Document storage key missing")
    try:
        response = _minio_client().get_object("documents", key)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Document object missing: {exc}")
    filename = row[5] or os.path.basename(key)
    headers = {"Content-Disposition": f'{disposition}; filename="{filename}"'}
    return StreamingResponse(response.stream(1024 * 1024), media_type=row[4] or "application/octet-stream", headers=headers)


@app.get("/documents/{doc_id}/view")
def view_document(doc_id: int, user=Depends(get_current_user)):
    return _stream_document(doc_id, user, "inline")


@app.get("/documents/{doc_id}/download")
def download_document(doc_id: int, user=Depends(get_current_user)):
    return _stream_document(doc_id, user, "attachment")


@app.put("/documents/{doc_id}", status_code=200)
def replace_document(doc_id: int, file: UploadFile = File(...), user=Depends(get_current_user)):
    conn = get_conn()
    try:
        row = _document_row(conn, doc_id)
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        _check_document_access(conn, row, user)
        filename, safe_name, size = _validate_upload(file)
        client = _minio_client()
        new_key = f"replaced/{int(datetime.utcnow().timestamp())}_{safe_name}"
        _store_object(client, "documents", new_key, file.file, size)
        file_url = f"{os.getenv('MINIO_ENDPOINT', 'minio:9000')}/documents/{new_key}"
        cur = conn.cursor()
        cur.execute("UPDATE documents SET file_url=%s, mime_type=%s, filename=%s, storage_key=%s WHERE id=%s RETURNING id, transaction_id, project_id, file_url, mime_type, filename, storage_key",
                    (file_url, file.content_type, filename, new_key, doc_id))
        updated = cur.fetchone()
        conn.commit()
        old_key = row[6] or (row[3].split('/documents/', 1)[-1] if '/documents/' in row[3] else None)
        if old_key and old_key != new_key:
            try:
                client.remove_object("documents", old_key)
            except Exception:
                pass
        return _document_dict(updated)
    except HTTPException:
        conn.rollback(); conn.close(); raise
    except Exception as exc:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=500, detail=f"replace_failed: {exc}")


@app.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, user=Depends(get_current_user)):
    conn = get_conn()
    try:
        row = _document_row(conn, doc_id)
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        _check_document_access(conn, row, user)
        cur = conn.cursor()
        cur.execute("DELETE FROM documents WHERE id=%s", (doc_id,))
        conn.commit()
        key = row[6] or (row[3].split('/documents/', 1)[-1] if '/documents/' in row[3] else None)
        if key:
            try:
                _minio_client().remove_object("documents", key)
            except Exception:
                pass
        return Response(status_code=204)
    except HTTPException:
        conn.rollback(); conn.close(); raise
    except Exception as exc:
        conn.rollback(); conn.close()
        raise HTTPException(status_code=500, detail=f"delete_failed: {exc}")
