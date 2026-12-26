from fastapi import FastAPI,Depends,HTTPException\nfrom fastapi.responses import FileResponse\nfrom pathlib import Path
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from pydantic import BaseModel,Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from decimal import Decimal
from uuid import uuid4
from .db import get_db
from .security import verify_password,hash_password,make_token,decode_token
from .config import settings
app=FastAPI(title='CRP Order API',version='2.0.0',description='CRP Order backend API')\nWEB_DIR=Path(__file__).resolve().parent.parent / 'web'\n@app.get('/',include_in_schema=False)\ndef web_home(): return FileResponse(WEB_DIR / 'index.html')\n@app.get('/manifest.json',include_in_schema=False)\ndef web_manifest(): return FileResponse(WEB_DIR / 'manifest.json',media_type='application/manifest+json')\n@app.get('/sw.js',include_in_schema=False)\ndef web_worker(): return FileResponse(WEB_DIR / 'sw.js',media_type='application/javascript')
bearer=HTTPBearer(auto_error=False)
ROLES={'ADMIN','RSM','DSM','PSO','DEPOT','UNASSIGNED'}
def current_user(c:HTTPAuthorizationCredentials=Depends(bearer)):
    if not c: raise HTTPException(401,'Authentication required')
    try: return decode_token(c.credentials)
    except Exception: raise HTTPException(401,'Invalid or expired token')
def allow(*roles):
    def dep(u=Depends(current_user)):
        if u.get('role') not in roles: raise HTTPException(403,'Permission denied')
        return u
    return dep
class Login(BaseModel): employee_id:str; password:str
class PasswordChange(BaseModel): old_password:str; new_password:str=Field(min_length=8,max_length=128)
class OrderLine(BaseModel): product_code:str; quantity:Decimal=Field(gt=0); free_quantity:Decimal=Field(default=0,ge=0)
class OrderCreate(BaseModel): customer_code:str; items:list[OrderLine]=Field(min_length=1); assigned_employee_id:str|None=None; idempotency_key:str=Field(min_length=8,max_length=100)
class EmployeeCreate(BaseModel): employee_id:str; employee_name:str; role:str='UNASSIGNED'; temporary_password:str=Field(min_length=8)
class RoleUpdate(BaseModel): role:str
class Reassign(BaseModel): employee_id:str
class CustomerCreate(BaseModel): customer_code:str; customer_name:str; address:str|None=None
class ProductVisibility(BaseModel): is_visible:bool
class Fulfillment(BaseModel): fulfillment_status:str

def audit(db,oid,actor,action,old=None,new=None):
    db.execute(text("INSERT INTO order_audit(order_id,actor_employee_id,action,old_value,new_value) VALUES(:o,:a,:x,CAST(:old AS jsonb),CAST(:new AS jsonb))"),{'o':oid,'a':actor,'x':action,'old':old,'new':new})
def is_admin(u): return u['role']=='ADMIN'
def team_ids(db,u):
    if u['role']=='ADMIN': return None
    if u['role']=='PSO': return [u['sub']]
    if u['role']=='DSM':
        return [r[0] for r in db.execute(text("SELECT employee_id FROM team_assignments WHERE manager_employee_id=:m AND active=true"),{'m':u['sub']})]
    if u['role']=='RSM':
        dsms=[r[0] for r in db.execute(text("SELECT employee_id FROM team_assignments WHERE manager_employee_id=:m AND active=true"),{'m':u['sub']})]
        if not dsms: return []
        return [r[0] for r in db.execute(text("SELECT employee_id FROM team_assignments WHERE manager_employee_id=ANY(:ids) AND active=true"),{'ids':dsms})]
    if u['role']=='DEPOT': return []
    return []
@app.get('/health')
def health(db:Session=Depends(get_db)):
    db.execute(text('SELECT 1')); return {'status':'ok','database':'connected','api_version':'2.0.0'}
@app.post('/auth/login')
def login(p:Login,db:Session=Depends(get_db)):
    r=db.execute(text('SELECT employee_id,role,password_hash,is_active,must_change_password FROM employees WHERE employee_id=:i'),{'i':p.employee_id.strip()}).mappings().first()
    if not r or not r['is_active'] or not r['password_hash'] or not verify_password(p.password,r['password_hash']): raise HTTPException(401,'Invalid credentials')
    return {'access_token':make_token(r['employee_id'],r['role']),'token_type':'bearer','employee_id':r['employee_id'],'role':r['role'],'must_change_password':r['must_change_password']}
@app.post('/auth/bootstrap-admin')
def bootstrap(db:Session=Depends(get_db)):
    eid=settings.bootstrap_admin_id; pw=settings.bootstrap_admin_password
    if not eid or not pw: raise HTTPException(404,'Bootstrap is disabled')
    count=db.execute(text("SELECT count(*) FROM employees WHERE role='ADMIN' AND password_hash IS NOT NULL")).scalar_one()
    if count: raise HTTPException(409,'An admin account is already configured')
    row=db.execute(text('SELECT employee_id FROM employees WHERE employee_id=:i'),{'i':eid}).first()
    if not row: raise HTTPException(404,'Bootstrap employee ID not found in employees table')
    db.execute(text("UPDATE employees SET role='ADMIN',password_hash=:p,must_change_password=true,updated_at=now() WHERE employee_id=:i"),{'p':hash_password(pw),'i':eid}); db.commit()
    return {'status':'admin_created','employee_id':eid,'next':'Login and change password; remove bootstrap secrets'}
@app.get('/me')
def me(u=Depends(current_user),db:Session=Depends(get_db)):
    r=db.execute(text('SELECT employee_id,employee_name,role,must_change_password FROM employees WHERE employee_id=:i AND is_active=true'),{'i':u['sub']}).mappings().first()
    if not r: raise HTTPException(401,'Employee inactive or missing')
    return dict(r)
@app.post('/auth/change-password')
def change(p:PasswordChange,u=Depends(current_user),db:Session=Depends(get_db)):
    r=db.execute(text('SELECT password_hash FROM employees WHERE employee_id=:i'),{'i':u['sub']}).first()
    if not r or not r[0] or not verify_password(p.old_password,r[0]): raise HTTPException(400,'Current password is incorrect')
    db.execute(text('UPDATE employees SET password_hash=:p,must_change_password=false,updated_at=now() WHERE employee_id=:i'),{'p':hash_password(p.new_password),'i':u['sub']}); db.commit(); return {'status':'password_changed'}
@app.get('/customers')
def customers(q:str='',limit:int=50,offset:int=0,u=Depends(current_user),db:Session=Depends(get_db)):
    limit=max(1,min(limit,100)); q='%'+q.strip()+'%'
    rows=db.execute(text("SELECT customer_code,customer_name,address FROM customers WHERE is_active=true AND (:q='%%' OR customer_name ILIKE :q OR customer_code ILIKE :q) ORDER BY customer_name LIMIT :l OFFSET :o"),{'q':q,'l':limit,'o':offset}).mappings().all()
    return {'items':[dict(x) for x in rows],'limit':limit,'offset':offset}
@app.post('/admin/customers',dependencies=[Depends(allow('ADMIN'))])
def add_customer(p:CustomerCreate,db:Session=Depends(get_db)):
    try: db.execute(text('INSERT INTO customers(customer_code,customer_name,address) VALUES(:c,:n,:a)'),p.model_dump()); db.commit()
    except Exception as e: db.rollback(); raise HTTPException(409,'Customer code already exists or data invalid')
    return {'status':'created'}
@app.get('/products')
def products(q:str='',limit:int=50,offset:int=0,u=Depends(current_user),db:Session=Depends(get_db)):
    limit=max(1,min(limit,100)); q='%'+q.strip()+'%'
    rows=db.execute(text("SELECT product_code,product_name,trade_price,vat_rate FROM products WHERE is_visible=true AND (:q='%%' OR product_name ILIKE :q OR product_code ILIKE :q) ORDER BY product_name LIMIT :l OFFSET :o"),{'q':q,'l':limit,'o':offset}).mappings().all()
    return {'items':[dict(x) for x in rows],'limit':limit,'offset':offset}
@app.patch('/admin/products/{code}/visibility',dependencies=[Depends(allow('ADMIN'))])
def visibility(code:str,p:ProductVisibility,db:Session=Depends(get_db)):
    n=db.execute(text('UPDATE products SET is_visible=:v WHERE product_code=:c'),{'v':p.is_visible,'c':code}).rowcount
    if not n: raise HTTPException(404,'Product not found')
    db.commit(); return {'status':'updated','is_visible':p.is_visible}
@app.post('/orders')
def create_order(p:OrderCreate,u=Depends(current_user),db:Session=Depends(get_db)):
    old=db.execute(text('SELECT id,order_no FROM orders WHERE idempotency_key=:k'),{'k':p.idempotency_key}).mappings().first()
    if old: return {'id':str(old['id']),'order_no':old['order_no'],'approval_status':'PENDING','duplicate':True}
    cust=db.execute(text('SELECT 1 FROM customers WHERE customer_code=:c AND is_active=true'),{'c':p.customer_code}).first()
    if not cust: raise HTTPException(404,'Customer not found')
    assigned=p.assigned_employee_id if is_admin(u) and p.assigned_employee_id else u['sub']
    if not db.execute(text('SELECT 1 FROM employees WHERE employee_id=:i AND is_active=true'),{'i':assigned}).first(): raise HTTPException(400,'Assigned employee invalid')
    order_no='CRP-'+uuid4().hex[:12].upper()
    oid=db.execute(text("INSERT INTO orders(order_no,customer_code,creator_employee_id,assigned_employee_id,approval_status,fulfillment_status,idempotency_key) VALUES(:n,:c,:creator,:assigned,'PENDING','SUBMITTED',:k) RETURNING id"),{'n':order_no,'c':p.customer_code,'creator':u['sub'],'assigned':assigned,'k':p.idempotency_key}).scalar_one()
    total=Decimal('0')
    for line in p.items:
        prod=db.execute(text('SELECT trade_price FROM products WHERE product_code=:c AND is_visible=true'),{'c':line.product_code}).first()
        if not prod: db.rollback(); raise HTTPException(400,'Product missing or hidden: '+line.product_code)
        total+=Decimal(str(prod[0]))*line.quantity
        db.execute(text('INSERT INTO order_items(order_id,product_code,quantity,trade_price,free_quantity) VALUES(:o,:c,:q,:p,:f)'),{'o':oid,'c':line.product_code,'q':line.quantity,'p':prod[0],'f':line.free_quantity})
    audit(db,oid,u['sub'],'ORDER_CREATED',None,'{"approval_status":"PENDING"}')
    db.commit(); return {'id':str(oid),'order_no':order_no,'approval_status':'PENDING','total_amount':str(total)}
@app.get('/orders')
def list_orders(limit:int=50,offset:int=0,status:str|None=None,u=Depends(current_user),db:Session=Depends(get_db)):
    ids=team_ids(db,u)
    if u['role']=='DEPOT': where="o.approval_status='SUCCESSFUL'"
    elif ids is None: where='true'
    else: where='o.assigned_employee_id=ANY(:ids)'
    if status: where+= ' AND o.approval_status=:s'
    rows=db.execute(text(f"SELECT o.id,o.order_no,o.customer_code,o.creator_employee_id,o.assigned_employee_id,o.approval_status,o.fulfillment_status,o.order_date,coalesce(sum(i.quantity*i.trade_price),0) total_amount FROM orders o LEFT JOIN order_items i ON i.order_id=o.id WHERE {where} GROUP BY o.id ORDER BY o.order_date DESC LIMIT :l OFFSET :off"),{'ids':ids,'s':status,'l':max(1,min(limit,100)),'off':offset}).mappings().all()
    return {'items':[dict(x) for x in rows]}
@app.post('/admin/orders/{order_id}/approve',dependencies=[Depends(allow('ADMIN'))])
def approve(order_id:str,u=Depends(current_user),db:Session=Depends(get_db)):
    r=db.execute(text("UPDATE orders SET approval_status='SUCCESSFUL',approved_by=:a,approved_at=now(),updated_at=now() WHERE id=:id AND approval_status='PENDING' RETURNING id"),{'a':u['sub'],'id':order_id}).first()
    if not r: raise HTTPException(404,'Pending order not found')
    audit(db,order_id,u['sub'],'ORDER_APPROVED'); db.commit(); return {'status':'SUCCESSFUL'}
@app.delete('/admin/orders/{order_id}',dependencies=[Depends(allow('ADMIN'))])
def delete_order(order_id:str,u=Depends(current_user),db:Session=Depends(get_db)):
    r=db.execute(text("UPDATE orders SET approval_status='DELETED',updated_at=now() WHERE id=:id AND approval_status='PENDING' RETURNING id"),{'id':order_id}).first()
    if not r: raise HTTPException(404,'Pending order not found')
    audit(db,order_id,u['sub'],'ORDER_DELETED'); db.commit(); return {'status':'DELETED'}
@app.patch('/admin/orders/{order_id}/reassign',dependencies=[Depends(allow('ADMIN'))])
def reassign(order_id:str,p:Reassign,u=Depends(current_user),db:Session=Depends(get_db)):
    r=db.execute(text('UPDATE orders SET assigned_employee_id=:e,updated_at=now() WHERE id=:id AND approval_status<>\'DELETED\' RETURNING id'),{'e':p.employee_id,'id':order_id}).first()
    if not r: raise HTTPException(404,'Order not found')
    audit(db,order_id,u['sub'],'ORDER_REASSIGNED',None,'{"assigned_employee_id":"'+p.employee_id+'"}'); db.commit(); return {'status':'reassigned'}
@app.patch('/depot/orders/{order_id}/fulfillment',dependencies=[Depends(allow('ADMIN','DEPOT'))])
def fulfillment(order_id:str,p:Fulfillment,u=Depends(current_user),db:Session=Depends(get_db)):
    allowed={'SENT_TO_DEPOT','PROCESSING','PARTIALLY_AVAILABLE','READY_FOR_DELIVERY','DELIVERED','REJECTED'}
    if p.fulfillment_status not in allowed: raise HTTPException(400,'Invalid fulfillment status')
    r=db.execute(text("UPDATE orders SET fulfillment_status=:s,updated_at=now() WHERE id=:id AND approval_status='SUCCESSFUL' RETURNING id"),{'s':p.fulfillment_status,'id':order_id}).first()
    if not r: raise HTTPException(404,'Approved order not found')
    audit(db,order_id,u['sub'],'FULFILLMENT_UPDATED'); db.commit(); return {'status':p.fulfillment_status}
@app.get('/sales/summary')
def sales_summary(u=Depends(current_user),db:Session=Depends(get_db)):
    ids=team_ids(db,u)
    if u['role']=='DEPOT': ids=None
    if ids is None: condition='true'
    else: condition='assigned_employee_id=ANY(:ids)'
    rows=db.execute(text(f"SELECT date_trunc('day',order_date)::date day, sum((SELECT coalesce(sum(quantity*trade_price),0) FROM order_items i WHERE i.order_id=o.id)) amount FROM orders o WHERE approval_status='SUCCESSFUL' AND {condition} AND order_date>=date_trunc('month',now())-interval '1 month' GROUP BY 1 ORDER BY 1"),{'ids':ids}).mappings().all()
    return {'approved_sales_only':True,'daily':[{'date':str(r['day']),'amount':str(r['amount'])} for r in rows]}
@app.get('/admin/summary',dependencies=[Depends(allow('ADMIN'))])
def admin_summary(db:Session=Depends(get_db)):
    return {t:db.execute(text(f'SELECT count(*) FROM {t}')).scalar_one() for t in ['employees','customers','products','orders']}
@app.post('/admin/employees',dependencies=[Depends(allow('ADMIN'))])
def add_employee(p:EmployeeCreate,db:Session=Depends(get_db)):
    if p.role not in ROLES: raise HTTPException(400,'Invalid role')
    try: db.execute(text('INSERT INTO employees(employee_id,employee_name,role,password_hash,must_change_password) VALUES(:i,:n,:r,:p,true)'),{'i':p.employee_id,'n':p.employee_name,'r':p.role,'p':hash_password(p.temporary_password)}); db.commit()
    except Exception: db.rollback(); raise HTTPException(409,'Employee ID already exists or invalid')
    return {'status':'created','must_change_password':True}
@app.patch('/admin/employees/{eid}/role',dependencies=[Depends(allow('ADMIN'))])
def set_role(eid:str,p:RoleUpdate,db:Session=Depends(get_db)):
    if p.role not in ROLES: raise HTTPException(400,'Invalid role')
    n=db.execute(text('UPDATE employees SET role=:r,updated_at=now() WHERE employee_id=:i'),{'r':p.role,'i':eid}).rowcount
    if not n: raise HTTPException(404,'Employee not found')
    db.commit(); return {'status':'updated'}
@app.post('/admin/employees/{eid}/reset-password',dependencies=[Depends(allow('ADMIN'))])
def reset_password(eid:str,db:Session=Depends(get_db)):
    temp=uuid4().hex[:12]+'A!'; n=db.execute(text('UPDATE employees SET password_hash=:p,must_change_password=true,updated_at=now() WHERE employee_id=:i'),{'p':hash_password(temp),'i':eid}).rowcount
    if not n: raise HTTPException(404,'Employee not found')
    db.commit(); return {'employee_id':eid,'temporary_password':temp,'must_change_password':True}
