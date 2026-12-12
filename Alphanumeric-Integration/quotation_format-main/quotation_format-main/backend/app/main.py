
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Authentication and users
from app.modules.auth.routes import router as auth_router
from app.modules.users.routes import router as users_router
from app.modules.projects import models as project_models
from app.modules.projects.routes import router as projects_router

# Automation Quotations
from app.modules.quotations.routes import router as quotation_router

# Lighting Quotations
from app.modules.lighting_quotation.router import (
    router as lighting_quotation_router,
)

# General Quotations
from app.modules.general_quotation.router import (
    router as general_quotation_router,
)
from app.modules.general_quotation.pdf_router import (
    router as general_pdf_router,
)
from app.modules.general_quotation.pdf_import_router import (
    router as general_pdf_import_router,
)
from app.modules.invoice.routers import router as invoice_router
from app.db.session import SessionLocal
from app.modules.invoice import models as invoice_models
from app.modules.pingo_screens.router import router as pingo_screens_router
from app.modules.pingo_screens import models as pingo_screens_models
from app.modules.purchase_order.router import router as purchase_order_router


load_dotenv()

app = FastAPI(
    title="AlphaNumeric Quotation Studio API",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.getenv(
            "FRONTEND_ORIGIN",
            "http://127.0.0.1:5174",
        ).rstrip("/")
    ],
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PATCH",
        "PUT",
        "DELETE",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
    ],
)

# Authentication
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(projects_router)

# Quotation modules
app.include_router(quotation_router)
app.include_router(lighting_quotation_router)
app.include_router(general_quotation_router)
app.include_router(general_pdf_router)
app.include_router(general_pdf_import_router)
app.include_router(invoice_router, prefix="/api/invoice")
app.include_router(pingo_screens_router)
app.include_router(purchase_order_router)


@app.on_event("startup")
def initialize_invoice_module():
    db = SessionLocal()
    try:
        if db.query(invoice_models.Company).count() == 0:
            db.add(invoice_models.Company(
                name="AlphaNumeric Innovations Private Limited",
                address="Hyderabad, Telangana, India",
                phone="",
                email="",
                gstin=None,
                state="Telangana",
                state_code="36",
                pan=None,
                bank_name="",
                account_holder="",
                account_number="",
                ifsc="",
                branch="",
            ))
        if db.query(invoice_models.Product).count() == 0:
            db.add_all([
                invoice_models.Product(name="Packaged Rice (5 kg)", description="Packaged rice, 5 kg", sku="DEMO-1", hsn_sac="", unit="Pkt", price=500, gst_rate=5, stock_quantity=100),
                invoice_models.Product(name="Wheat Flour (5 kg)", description="Wheat flour, 5 kg", sku="DEMO-2", hsn_sac="", unit="Pkt", price=400, gst_rate=5, stock_quantity=100),
                invoice_models.Product(name="Packaged Sugar (5 kg)", description="Packaged sugar, 5 kg", sku="DEMO-3", hsn_sac="", unit="Pkt", price=250, gst_rate=5, stock_quantity=100),
            ])
        db.commit()
    finally:
        db.close()

# Automation catalogue images
CATALOGUE_DIR = (
    Path(__file__).parent
    / "modules"
    / "quotations"
    / "assets"
    / "catalogue"
)

app.mount(
    "/api/catalogue-images",
    StaticFiles(directory=str(CATALOGUE_DIR)),
    name="catalogue-images",
)


@app.get("/health")
def health():
    return {"status": "ok"}
