# -*- coding: utf-8 -*-
"""
MỘC POS - Mini POS cho quán trà sữa, cà phê, bánh ngọt.
Chạy ứng dụng: streamlit run app.py
"""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, date, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# =========================================================
# 1. CẤU HÌNH GIAO DIỆN
# =========================================================

st.set_page_config(
    page_title="Mộc POS | Quản lý bán hàng",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif;
}

.stApp {
    background: #f7f7f4;
}

section[data-testid="stSidebar"] {
    background: #203b35;
}

section[data-testid="stSidebar"] * {
    color: #f7f4ec !important;
}

.hero {
    background: linear-gradient(115deg, #203b35, #42665a);
    color: white;
    padding: 22px 26px;
    border-radius: 18px;
    margin-bottom: 18px;
}

.hero h1 {
    color: white;
    margin: 0;
    font-size: 28px;
}

.hero p {
    color: #e1ebe5;
    margin: 6px 0 0 0;
}

.metric-card {
    background: white;
    border: 1px solid #e8e9e3;
    border-radius: 14px;
    padding: 15px 17px;
    min-height: 88px;
}

.metric-label {
    color: #68736c;
    font-size: 12px;
}

.metric-value {
    color: #203b35;
    font-size: 22px;
    font-weight: 800;
    margin-top: 5px;
}

.small-muted {
    color: #6c756f;
    font-size: 12px;
}

div[data-testid="stButton"] button {
    border-radius: 10px;
}

div[data-testid="stButton"] button[kind="primary"] {
    background: #315b4d;
    border-color: #315b4d;
}

hr {
    border-color: #e7e9e3;
}
</style>
""", unsafe_allow_html=True)


# =========================================================
# 2. HẰNG SỐ VÀ HÀM TIỆN ÍCH
# =========================================================

DB_PATH = os.getenv("POS_DB_PATH", "pos.db")

CATEGORIES = [
    "Trà sữa",
    "Trà trái cây",
    "Cà phê",
    "Đá xay",
    "Bánh ngọt",
    "Đồ ăn nhẹ",
    "Khác",
]

SIZES = {
    "S": 0,
    "M": 5000,
    "L": 10000,
}

TOPPING_DEFAULTS = [
    ("Trân châu đen", 7000),
    ("Trân châu trắng", 7000),
    ("Thạch trái cây", 6000),
    ("Pudding trứng", 8000),
    ("Kem cheese", 10000),
    ("Shot espresso", 10000),
]

PAYMENT_METHODS = [
    "Tiền mặt",
    "Chuyển khoản",
    "Thẻ",
    "Khác",
]


def money(value: Any) -> str:
    """Định dạng tiền Việt Nam."""
    return f"{int(round(float(value or 0))):,}".replace(",", ".") + " đ"


def safe_float(value: Any, default: float = 0.0) -> float:
    """Chuyển giá trị sang số không âm."""
    try:
        result = float(value)
        return result if result >= 0 else default
    except (TypeError, ValueError):
        return default


def get_conn():
    """Tạo kết nối SQLite."""
    conn = sqlite3.connect(
        DB_PATH,
        check_same_thread=False,
        timeout=20
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# =========================================================
# 3. KHỞI TẠO CƠ SỞ DỮ LIỆU
# =========================================================

def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL CHECK(price >= 0),
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS toppings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            price INTEGER NOT NULL CHECK(price >= 0),
            active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_code TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            customer_name TEXT,
            customer_phone TEXT,
            staff_name TEXT,
            order_note TEXT,
            subtotal INTEGER NOT NULL,
            discount_type TEXT NOT NULL,
            discount_value REAL NOT NULL,
            discount_amount INTEGER NOT NULL,
            surcharge INTEGER NOT NULL,
            vat_percent REAL NOT NULL,
            vat_amount INTEGER NOT NULL,
            total INTEGER NOT NULL,
            received INTEGER NOT NULL,
            change_amount INTEGER NOT NULL,
            payment_method TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Đã thanh toán'
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL
                REFERENCES orders(id) ON DELETE CASCADE,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            size TEXT NOT NULL,
            size_price INTEGER NOT NULL,
            toppings_text TEXT NOT NULL,
            toppings_price INTEGER NOT NULL,
            sugar TEXT NOT NULL,
            ice TEXT NOT NULL,
            temperature TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price INTEGER NOT NULL,
            line_total INTEGER NOT NULL,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS shop_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        );
        """)

        # Chỉ thêm sản phẩm mẫu trong lần chạy đầu tiên.
        product_count = conn.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]

        if product_count == 0:
            sample_products = [
                ("Trà sữa truyền thống", "Trà sữa", 30000),
                ("Trà sữa matcha", "Trà sữa", 35000),
                ("Trà đào cam sả", "Trà trái cây", 35000),
                ("Trà vải", "Trà trái cây", 32000),
                ("Bạc xỉu", "Cà phê", 29000),
                ("Cà phê sữa", "Cà phê", 27000),
                ("Matcha đá xay", "Đá xay", 45000),
                ("Chocolate đá xay", "Đá xay", 45000),
                ("Bánh tiramisu", "Bánh ngọt", 42000),
                ("Croissant bơ", "Bánh ngọt", 30000),
                ("Khoai tây chiên", "Đồ ăn nhẹ", 35000),
                ("Sandwich gà", "Đồ ăn nhẹ", 39000),
            ]

            conn.executemany(
                """
                INSERT INTO products
                (name, category, price, created_at)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (
                        name,
                        category,
                        price,
                        datetime.now().isoformat(timespec="seconds")
                    )
                    for name, category, price in sample_products
                ]
            )

        topping_count = conn.execute(
            "SELECT COUNT(*) FROM toppings"
        ).fetchone()[0]

        if topping_count == 0:
            conn.executemany(
                "INSERT INTO toppings(name, price) VALUES (?, ?)",
                TOPPING_DEFAULTS
            )


init_db()


# =========================================================
# 4. ĐỌC DỮ LIỆU TỪ DATABASE
# =========================================================

def read_products(active_only=True):
    with get_conn() as conn:
        sql = "SELECT * FROM products"

        if active_only:
            sql += " WHERE active = 1"

        sql += " ORDER BY category, name"

        return pd.read_sql_query(sql, conn)


def read_toppings(active_only=True):
    with get_conn() as conn:
        sql = "SELECT * FROM toppings"

        if active_only:
            sql += " WHERE active = 1"

        sql += " ORDER BY name"

        return pd.read_sql_query(sql, conn)


def read_order_items(order_id: int):
    with get_conn() as conn:
        return pd.read_sql_query(
            """
            SELECT *
            FROM order_items
            WHERE order_id = ?
            ORDER BY id
            """,
            conn,
            params=(order_id,)
        )


def get_order(order_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,)
        ).fetchone()

        return dict(row) if row else None


# =========================================================
# 5. SESSION STATE
# =========================================================

if "cart" not in st.session_state:
    st.session_state.cart = []

if "last_order_id" not in st.session_state:
    st.session_state.last_order_id = None

if "confirm_clear" not in st.session_state:
    st.session_state.confirm_clear = False

if "selected_product" not in st.session_state:
    st.session_state.selected_product = None


# =========================================================
# 6. TÍNH TOÁN HÓA ĐƠN
# =========================================================

def cart_subtotal(cart):
    return sum(
        int(item["line_total"])
        for item in cart
    )


def calculate_totals(
    subtotal,
    discount_type,
    discount_value,
    surcharge,
    vat_percent
):
    """Tính tiền, giới hạn giảm giá để không phát sinh số âm."""

    subtotal = max(0, int(subtotal))
    discount_value = safe_float(discount_value)

    if discount_type == "Phần trăm":
        discount = min(
            subtotal,
            int(round(
                subtotal * min(discount_value, 100) / 100
            ))
        )

    elif discount_type == "Số tiền":
        discount = min(
            subtotal,
            int(round(discount_value))
        )

    else:
        discount = 0

    surcharge = max(
        0,
        int(round(safe_float(surcharge)))
    )

    taxable = max(
        0,
        subtotal - discount + surcharge
    )

    vat_percent = min(
        100,
        safe_float(vat_percent)
    )

    vat = int(round(
        taxable * vat_percent / 100
    ))

    total = max(
        0,
        taxable + vat
    )

    return {
        "subtotal": subtotal,
        "discount": discount,
        "surcharge": surcharge,
        "vat": vat,
        "total": total,
    }


def make_invoice_code():
    """Tạo mã hóa đơn duy nhất."""
    return (
        "POS-"
        + datetime.now().strftime("%y%m%d-%H%M%S")
        + "-"
        + uuid.uuid4().hex[:4].upper()
    )


def save_order(
    cart,
    customer_name,
    customer_phone,
    staff,
    order_note,
    totals,
    discount_type,
    discount_value,
    vat_percent,
    received,
    payment_method
):
    """Lưu đơn hàng và từng dòng sản phẩm vào SQLite."""

    if not cart:
        raise ValueError("Giỏ hàng đang trống.")

    if received < totals["total"]:
        raise ValueError("Số tiền khách đưa chưa đủ thanh toán.")

    invoice_code = make_invoice_code()

    created_at = datetime.now().isoformat(
        timespec="seconds"
    )

    change_amount = received - totals["total"]

    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO orders (
                invoice_code,
                created_at,
                customer_name,
                customer_phone,
                staff_name,
                order_note,
                subtotal,
                discount_type,
                discount_value,
                discount_amount,
                surcharge,
                vat_percent,
                vat_amount,
                total,
                received,
                change_amount,
                payment_method,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_code,
                created_at,
                customer_name.strip(),
                customer_phone.strip(),
                staff.strip(),
                order_note.strip(),
                totals["subtotal"],
                discount_type,
                discount_value,
                totals["discount"],
                totals["surcharge"],
                vat_percent,
                totals["vat"],
                totals["total"],
                received,
                change_amount,
                payment_method,
                "Đã thanh toán",
            )
        )

        order_id = cursor.lastrowid

        for item in cart:
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id,
                    product_name,
                    category,
                    size,
                    size_price,
                    toppings_text,
                    toppings_price,
                    sugar,
                    ice,
                    temperature,
                    quantity,
                    unit_price,
                    line_total,
                    note
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item["name"],
                    item["category"],
                    item["size"],
                    item["size_price"],
                    ", ".join(item["toppings"])
                    if item["toppings"] else "Không",
                    item["toppings_price"],
                    item["sugar"],
                    item["ice"],
                    item["temperature"],
                    item["quantity"],
                    item["unit_price"],
                    item["line_total"],
                    item["note"],
                )
            )

    return order_id
