from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from contextlib import closing
from datetime import date
from typing import Optional
from database import get_connection

# --------------------------------------------------
# 1. Initialize FastAPI
# --------------------------------------------------

app = FastAPI(
    title="CedarTech Company API",
    description="Simulated CedarTech business services",
    version="1.0.0"
)


# --------------------------------------------------
# 2. Failure simulation configuration
# --------------------------------------------------

simulation = {
    "inventory_outage": False,
    "tracking_outage": False
}


def check_service(service_name):

    if simulation.get(service_name, False):

        raise HTTPException(
            status_code=503,
            detail="Service temporarily unavailable."
        )


# --------------------------------------------------
# 3. Demo customer identity
# --------------------------------------------------

def verify_customer(customer_id):

    if not customer_id:
        raise HTTPException(
            status_code=401,
            detail="Customer identification required."
        )

    with closing(get_connection()) as conn:

        customer = conn.execute("""
            SELECT customer_id
            FROM customers
            WHERE customer_id = ?
        """, (customer_id,)).fetchone()

    if customer is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid customer identity."
        )

    return customer_id


# --------------------------------------------------
# 4. Health check
# --------------------------------------------------

@app.get("/health")
def health_check():

    return {
        "company": "CedarTech Electronics",
        "status": "online",
        "version": "1.0.0"
    }


# --------------------------------------------------
# 5. Search products
# --------------------------------------------------

@app.get("/products")
def search_products(query: str = ""):

    with closing(get_connection()) as conn:

        products = conn.execute("""
            SELECT
                product_id,
                name,
                category,
                brand,
                price,
                color,
                warranty_months
            FROM products
            WHERE name LIKE ?
               OR category LIKE ?
               OR brand LIKE ?
            ORDER BY CASE WHEN lower(name) = lower(?) THEN 0 ELSE 1 END, name
            LIMIT 50
        """, (
            f"%{query}%",
            f"%{query}%",
            f"%{query}%", query
        )).fetchall()

    return {
        "count": len(products),
        "products": [dict(p) for p in products]
    }


# --------------------------------------------------
# 6. Retrieve live inventory
# --------------------------------------------------

@app.get("/inventory/{product_id}")
def check_inventory(product_id: str):

    check_service("inventory_outage")

    with closing(get_connection()) as conn:

        product = conn.execute("""
            SELECT
                p.product_id,
                p.name,
                p.price,
                p.catalog_stock,
                i.available_stock,
                i.last_updated
            FROM products p
            JOIN inventory i
                ON p.product_id = i.product_id
            WHERE p.product_id = ?
        """, (product_id,)).fetchone()

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found."
        )

    conflict = (
        product["catalog_stock"]
        != product["available_stock"]
    )

    return {
        "product_id": product["product_id"],
        "name": product["name"],
        "price": product["price"],
        "currency": "USD",
        "available_stock": product["available_stock"],
        "in_stock": product["available_stock"] > 0,
        "catalog_stock": product["catalog_stock"],
        "data_conflict": conflict,
        "authoritative_source": "live_inventory",
        "last_updated": product["last_updated"]
    }


# --------------------------------------------------
# 7. Retrieve an authorized order
# --------------------------------------------------

def get_authorized_order(order_id, customer_id):

    customer_id = verify_customer(customer_id)

    with closing(get_connection()) as conn:

        order = conn.execute("""
            SELECT
                o.order_id,
                o.customer_id,
                o.order_date,
                o.delivery_date,
                o.quantity,
                o.status,
                o.payment_status,
                p.product_id,
                p.name AS product_name,
                p.warranty_months
            FROM orders o
            JOIN products p
                ON o.product_id = p.product_id
            WHERE o.order_id = ?
              AND o.customer_id = ?
        """, (order_id, customer_id)).fetchone()

    if order is None:

        raise HTTPException(
            status_code=404,
            detail="Order not found or access denied."
        )

    return dict(order)


@app.get("/orders/{order_id}")
def track_order(
    order_id: str,
    x_customer_id: Optional[str] = Header(default=None)
):

    check_service("tracking_outage")

    order = get_authorized_order(
        order_id,
        x_customer_id
    )

    return {
        "order_id": order["order_id"],
        "product_name": order["product_name"],
        "quantity": order["quantity"],
        "order_date": order["order_date"],
        "status": order["status"],
        "delivery_date": order["delivery_date"],
        "payment_status": order["payment_status"],
        "warranty_months": order["warranty_months"],
        "authoritative_source": "order_tracking"
    }


# --------------------------------------------------
# 8. Check active promotions
# --------------------------------------------------

@app.get("/promotions/{product_id}")
def check_promotions(product_id: str):

    today = date.today().isoformat()

    with closing(get_connection()) as conn:

        product = conn.execute("""
            SELECT product_id, name, price
            FROM products
            WHERE product_id = ?
        """, (product_id,)).fetchone()

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found."
            )

        promotions = conn.execute("""
            SELECT
                promotion_id,
                discount_percent,
                expiry_date
            FROM promotions
            WHERE product_id = ?
              AND active = 1
              AND expiry_date >= ?
            ORDER BY discount_percent DESC
        """, (product_id, today)).fetchall()

    result = []

    for promotion in promotions:

        discount = promotion["discount_percent"]

        final_price = round(
            product["price"] * (1 - discount / 100),
            2
        )

        result.append({
            "promotion_id": promotion["promotion_id"],
            "discount_percent": discount,
            "expiry_date": promotion["expiry_date"],
            "original_price": product["price"],
            "discounted_price": final_price
        })

    return {
        "product_id": product_id,
        "product_name": product["name"],
        "currency": "USD",
        "active_promotions": result
    }


# --------------------------------------------------
# 9. Preliminary return eligibility
# --------------------------------------------------

RETURN_PERIOD_DAYS = 14
RETURN_POLICY_VERSION = "2.0"


@app.get("/returns/{order_id}")
def check_return_eligibility(
    order_id: str,
    x_customer_id: Optional[str] = Header(default=None)
):

    check_service("tracking_outage")

    order = get_authorized_order(
        order_id,
        x_customer_id
    )

    if (
        order["status"] != "Delivered"
        or not order["delivery_date"]
    ):

        return {
            "order_id": order_id,
            "preliminary_eligible": False,
            "reason": "Confirmed delivery is required.",
            "human_review_required": True,
            "final_approval": False
        }

    delivery_date = date.fromisoformat(
        order["delivery_date"]
    )

    days_since_delivery = (
        date.today() - delivery_date
    ).days

    eligible = (
        0 <= days_since_delivery <= RETURN_PERIOD_DAYS
    )

    return {
        "order_id": order_id,
        "product_name": order["product_name"],
        "days_since_delivery": days_since_delivery,
        "return_period_days": RETURN_PERIOD_DAYS,
        "policy_version": RETURN_POLICY_VERSION,
        "preliminary_eligible": eligible,
        "reason": (
            "Within the standard return period."
            if eligible
            else "Outside the standard return period."
        ),
        "human_review_required": True,
        "final_approval": False
    }


# --------------------------------------------------
# 10. Human support ticket model
# --------------------------------------------------

class SupportTicket(BaseModel):

    order_id: Optional[str] = None

    issue_type: str = Field(
        min_length=1,
        max_length=100
    )

    description: str = Field(
        min_length=1,
        max_length=2000
    )

    escalation_reason: str = Field(
        min_length=1,
        max_length=500
    )


# --------------------------------------------------
# 11. Create human support ticket
# --------------------------------------------------

@app.post("/support/tickets", status_code=201)
def create_support_ticket(
    ticket: SupportTicket,
    x_customer_id: Optional[str] = Header(default=None)
):

    customer_id = verify_customer(x_customer_id)

    if ticket.order_id:

        get_authorized_order(
            ticket.order_id,
            customer_id
        )

    with closing(get_connection()) as conn:

        cursor = conn.execute("""
            INSERT INTO support_tickets (
                customer_id,
                order_id,
                issue_type,
                description,
                escalation_reason
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            customer_id,
            ticket.order_id,
            ticket.issue_type,
            ticket.description,
            ticket.escalation_reason
        ))

        conn.commit()

        ticket_id = cursor.lastrowid

    return {
        "ticket_id": ticket_id,
        "status": "Open",
        "message": "Case submitted for human review.",
        "automatic_approval": False
    }


# --------------------------------------------------
# 12. Demo failure simulation controls
# --------------------------------------------------

class SimulationSettings(BaseModel):

    inventory_outage: bool = False
    tracking_outage: bool = False


@app.get("/simulation")
def get_simulation_settings():

    return simulation.copy()


@app.post("/simulation")
def update_simulation_settings(
    settings: SimulationSettings
):

    simulation.update(settings.model_dump())

    return {
        "message": "Simulation settings updated.",
        "settings": simulation.copy()
    }

# V2 authenticated API boundary (enabled by CEDARTECH_SECURE_MODE=1).
import os
from fastapi import Request
from fastapi.responses import JSONResponse
from enterprise import verify, login, observe, blocked, snapshot, audit_staff_action
from dotenv import load_dotenv
load_dotenv()

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post('/auth/login')
def authenticate(body: LoginRequest):
    token=login(body.username,body.password)
    if not token: raise HTTPException(401,'Invalid credentials')
    return {'token':token}

@app.middleware('http')
async def enterprise_boundary(request: Request, call_next):
    path=request.url.path
    staff_identity = None
    customer_id = request.headers.get('X-Customer-ID')
    if os.getenv('CEDARTECH_SECURE_MODE')=='1' and path not in ['/health','/auth/login','/docs','/openapi.json','/redoc']:
        identity=verify(request.headers.get('Authorization','').removeprefix('Bearer '))
        if not identity: return JSONResponse({'detail':'Authentication required'},401)
        if path in ['/simulation','/incidents'] and identity['role']!='admin': return JSONResponse({'detail':'Administrator required'},403)
        if path.startswith(('/orders/','/returns/','/support/tickets')):
            if identity['role'] in ('admin','support'):
                if not customer_id: return JSONResponse({'detail':'Customer identification required'},401)
                staff_identity = identity
            elif customer_id != identity['sub']:
                return JSONResponse({'detail':'Customer identity mismatch'},403)
    service='inventory' if path.startswith('/inventory/') else 'tracking' if path.startswith(('/orders/','/returns/')) else None
    enabled=os.getenv('CEDARTECH_CIRCUIT_BREAKER')=='1'
    # Record staff intent before execution; fail closed if audit storage fails.
    if staff_identity:
        try:
            audit_staff_action(staff_identity, customer_id, request.method, path, 0)
        except Exception:
            return JSONResponse({'detail':'Staff audit unavailable'},503)
    if enabled and service and blocked(service):
        response = JSONResponse({'detail':'Service temporarily isolated'},503)
    else:
        response=await call_next(request)
        if enabled and service and response.status_code in (503,200): observe(service,response.status_code==503)
    if staff_identity:
        try:
            audit_staff_action(staff_identity, customer_id, request.method, path, response.status_code)
        except Exception:
            # Intent is already persisted; do not misreport a completed write.
            import logging
            logging.getLogger(__name__).exception('Staff audit outcome unavailable')
    return response

@app.get('/incidents')
def incident_status(): return snapshot()

class ChannelMessage(BaseModel):
    channel: str
    message: str = Field(min_length=1,max_length=2000)

@app.post('/channels/message')
def channel_message(body: ChannelMessage, request: Request):
    # Always authenticated, even in legacy demo mode. No caller-supplied customer ID.
    identity=verify(request.headers.get('Authorization','').removeprefix('Bearer '))
    if not identity: raise HTTPException(401,'Authentication required')
    if body.channel not in ('whatsapp-simulated','sms-simulated','web'): raise HTTPException(400,'Unsupported channel')
    from agent import CedarTechAgent
    from enterprise import session_token
    ctx=session_token.set(request.headers['Authorization'].removeprefix('Bearer '))
    try:
        agent=CedarTechAgent(identity['sub']); answer=agent.chat(body.message)
        return {'channel':body.channel,'response':answer,'simulation':True,'single_turn':True}
    finally: session_token.reset(ctx)
