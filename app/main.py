from datetime import datetime
from decimal import Decimal
from enum import StrEnum

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.db import get_connection, get_db
from app.fees import calculate_fee

MIN_AMOUNT = Decimal("10")
MAX_AMOUNT = Decimal("1000")
MAX_ID = 2**63 - 1  # largest BIGINT: a huge id gives a 400, not a database error

# The one place that maps database column names to the API's field names.
TRANSFER_COLUMNS = """
    id,
    customer_id  AS "customerId",
    recipient_id AS "recipientId",
    amount, fee, total, status,
    created_at   AS "createdAt"
"""

app = FastAPI(title="Wiremit transfers")


class TransferStatus(StrEnum):
    PENDING = "PENDING"
    PAID = "PAID"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TransferIn(BaseModel):
    customerId: int = Field(gt=0, le=MAX_ID)
    recipientId: int = Field(gt=0, le=MAX_ID)
    amount: Decimal = Field(
        ge=MIN_AMOUNT, le=MAX_AMOUNT, decimal_places=2, allow_inf_nan=False
    )


class TransferOut(BaseModel):
    id: int
    customerId: int
    recipientId: int
    amount: Decimal  # serialised as a string, e.g. "103.00", never a float
    fee: Decimal
    total: Decimal
    status: TransferStatus
    createdAt: datetime


@app.exception_handler(RequestValidationError)
def invalid_input(request, exc):
    """The brief wants 400 (FastAPI's default is 422) with a clear message."""
    errors = [
        {
            "field": ".".join(str(part) for part in e["loc"] if part != "body")
            or "body",
            "message": e["msg"],
        }
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=400, content={"detail": "Invalid input", "errors": errors}
    )


@app.exception_handler(psycopg.OperationalError)
def database_unreachable(request, exc):
    return JSONResponse(status_code=503, content={"detail": "Database unreachable"})


@app.get("/health")
def health():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="Database unreachable")
    return {"status": "ok"}


@app.post("/transfers", status_code=201, response_model=TransferOut)
def create_transfer(body: TransferIn, conn=Depends(get_db)):
    customer = conn.execute(
        "SELECT 1 FROM customers WHERE id = %s", (body.customerId,)
    ).fetchone()
    if customer is None:
        raise HTTPException(status_code=400, detail="Customer does not exist")

    recipient = conn.execute(
        "SELECT 1 FROM recipients WHERE id = %s AND customer_id = %s",
        (body.recipientId, body.customerId),
    ).fetchone()
    if recipient is None:
        raise HTTPException(
            status_code=400,
            detail="Recipient does not exist or does not belong to this customer",
        )

    fee = calculate_fee(body.amount)
    total = body.amount + fee
    row = conn.execute(
        f"""
        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
        VALUES (%s, %s, %s, %s, %s, 'PENDING')
        RETURNING {TRANSFER_COLUMNS}
        """,
        (body.customerId, body.recipientId, body.amount, fee, total),
    ).fetchone()
    conn.commit()
    return row


@app.get("/transfers/{transfer_id}", response_model=TransferOut)
def get_transfer(transfer_id: int = Path(gt=0, le=MAX_ID), conn=Depends(get_db)):
    row = conn.execute(
        f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE id = %s", (transfer_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Transfer not found")
    return row


@app.patch("/transfers/{transfer_id}/cancel", response_model=TransferOut)
def cancel_transfer(transfer_id: int = Path(gt=0, le=MAX_ID), conn=Depends(get_db)):
    # One UPDATE that only matches PENDING rows: the check and the change happen
    # together, so two requests can't both "win".
    row = conn.execute(
        f"""
        UPDATE transfers SET status = 'CANCELLED'
        WHERE id = %s AND status = 'PENDING'
        RETURNING {TRANSFER_COLUMNS}
        """,
        (transfer_id,),
    ).fetchone()
    if row is None:
        current = conn.execute(
            "SELECT status FROM transfers WHERE id = %s", (transfer_id,)
        ).fetchone()
        if current is None:
            raise HTTPException(status_code=404, detail="Transfer not found")
        raise HTTPException(
            status_code=409,
            detail=f"Only PENDING transfers can be cancelled; this one is {current['status']}",
        )
    conn.commit()
    return row


@app.get("/customers/{customer_id}/transfers", response_model=list[TransferOut])
def list_customer_transfers(
    customer_id: int = Path(gt=0, le=MAX_ID),
    status: TransferStatus | None = None,
    conn=Depends(get_db),
):
    customer = conn.execute(
        "SELECT 1 FROM customers WHERE id = %s", (customer_id,)
    ).fetchone()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    sql = f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE customer_id = %s"
    params = [customer_id]
    if status is not None:
        sql += " AND status = %s"
        params.append(status.value)
    sql += " ORDER BY created_at DESC, id DESC"
    return conn.execute(sql, params).fetchall()
