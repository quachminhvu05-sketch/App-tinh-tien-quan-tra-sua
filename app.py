# -*- coding: utf-8 -*-
"""
MINI POS - Ứng dụng tính bill cho quán trà sữa, cà phê và đồ ăn nhẹ.
Chạy bằng lệnh: streamlit run app.py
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
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)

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
    background: linear-gradient(115deg,#203b35,#42665a);
    color: #fff;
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

.product-card {
    border: 1px solid #e5e8e1;
    background: white;
    border-radius: 14px;
    padding: 13px;
    min-height: 90px;
}

.small-muted {
    color: #6c756f;
    font-size: 12px;
}

div[data-testid="stButton"] button[kind="primary"] {
    background: #315b4d;
    border-color: #315b4d;
    border-radius: 10px;
}

div[data-testid="stButton"] button {
    border-radius: 10px;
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
    """Định dạng số tiền theo tiền Việt Nam."""
    return f"{int(round(float(value or 0))):,}".replace(",", ".") + " đ"


def safe_float(value: Any, default: float = 0.0) -> float:
    """Chuyển dữ liệu thành số thực không âm."""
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
            order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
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
        """)

        # Tạo dữ liệu sản phẩm mẫu nếu database chưa có sản phẩm.
        count = conn.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]

        if count == 0:
            samples = [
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
                INSERT INTO products(name, category, price, created_at)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (
                        name,
                        category,
                        price,
                        datetime.now().isoformat(timespec="seconds")
                    )
                    for name, category, price in samples
                ]
            )

        # Tạo topping mẫu nếu chưa có topping.
        count_t = conn.execute(
            "SELECT COUNT(*) FROM toppings"
        ).fetchone()[0]

        if count_t == 0:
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

        return pd.read_sql_query(
            sql + " ORDER BY category, name",
            conn
        )


def read_toppings(active_only=True):
    with get_conn() as conn:
        sql = "SELECT * FROM toppings"

        if active_only:
            sql += " WHERE active = 1"

        return pd.read_sql_query(
            sql + " ORDER BY name",
            conn
        )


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

if "notice" not in st.session_state:
    st.session_state.notice = None


# =========================================================
# 6. TÍNH TOÁN BILL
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
    subtotal = max(0, int(subtotal))
    discount_value = max(0.0, safe_float(discount_value))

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
        100.0,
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
        "total": total
    }


def make_invoice_code():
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
    if not cart:
        raise ValueError("Giỏ hàng đang trống.")

    if received < totals["total"]:
        raise ValueError("Số tiền khách đưa chưa đủ thanh toán.")

    code = make_invoice_code()
    created = datetime.now().isoformat(timespec="seconds")
    change = received - totals["total"]

    with get_conn() as conn:
        cur = conn.execute("""
            INSERT INTO orders(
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
        """, (
            code,
            created,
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
            change,
            payment_method,
            "Đã thanh toán"
        ))

        order_id = cur.lastrowid

        for item in cart:
            conn.execute("""
                INSERT INTO order_items(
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
            """, (
                order_id,
                item["name"],
                item["category"],
                item["size"],
                item["size_price"],
                ", ".join(item["toppings"]) if item["toppings"] else "Không",
                item["toppings_price"],
                item["sugar"],
                item["ice"],
                item["temperature"],
                item["quantity"],
                item["unit_price"],
                item["line_total"],
                item["note"]
            ))

    return order_id


# =========================================================
# 7. XUẤT HÓA ĐƠN PDF
# =========================================================

def build_receipt_pdf(
    order,
    items,
    shop_name,
    shop_address,
    shop_phone
):
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=17 * mm,
        leftMargin=17 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm
    )

    styles = getSampleStyleSheet()

    # Ưu tiên font Unicode để PDF hiển thị tiếng Việt.
    font_regular = "Helvetica"
    font_bold = "Helvetica-Bold"

    regular_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]

    bold_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ]

    regular_path = next(
        (p for p in regular_candidates if os.path.exists(p)),
        None
    )

    bold_path = next(
        (p for p in bold_candidates if os.path.exists(p)),
        None
    )

    try:
        if regular_path:
            pdfmetrics.registerFont(
                TTFont("POSUnicode", regular_path)
            )
            font_regular = "POSUnicode"

        if bold_path:
            pdfmetrics.registerFont(
                TTFont("POSUnicode-Bold", bold_path)
            )
            font_bold = "POSUnicode-Bold"

    except Exception:
        font_regular = "Helvetica"
        font_bold = "Helvetica-Bold"

    title = ParagraphStyle(
        "ReceiptTitle",
        parent=styles["Title"],
        fontName=font_bold,
        fontSize=19,
        leading=23,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#203b35")
    )

    center = ParagraphStyle(
        "CenterVN",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=9,
        leading=13,
        alignment=TA_CENTER
    )

    normal = ParagraphStyle(
        "NormalVN",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=9,
        leading=13
    )

    story = [
        Paragraph(
            shop_name.replace("&", "&amp;"),
            title
        ),
        Paragraph(
            shop_address.replace("&", "&amp;") if shop_address else " ",
            center
        ),
        Paragraph(
            f"Điện thoại: {shop_phone}" if shop_phone else " ",
            center
        ),
        Spacer(1, 7 * mm),
        Paragraph(
            "<b>HÓA ĐƠN THANH TOÁN</b>",
            ParagraphStyle(
                "BillHead",
                parent=title,
                fontSize=14,
                leading=18
            )
        ),
        Spacer(1, 3 * mm),
        Paragraph(
            f"Mã hóa đơn: <b>{order['invoice_code']}</b>",
            normal
        ),
        Paragraph(
            f"Thời gian: {order['created_at'].replace('T', ' ')}",
            normal
        ),
        Paragraph(
            f"Nhân viên: {order['staff_name'] or '—'}",
            normal
        ),
        Paragraph(
            f"Khách hàng: {order['customer_name'] or 'Khách lẻ'}",
            normal
        ),
        Paragraph(
            f"Điện thoại: {order['customer_phone'] or '—'}",
            normal
        ),
        Spacer(1, 4 * mm),
    ]

    rows = [
        ["Món / tùy chọn", "SL", "Đơn giá", "Thành tiền"]
    ]

    for item in items:
        detail = (
            f"<b>{item['product_name']}</b><br/>"
            f"Size {item['size']} (+{money(item['size_price'])}) · "
            f"Topping: {item['toppings_text']}<br/>"
            f"Đường: {item['sugar']} · "
            f"Đá: {item['ice']} · "
            f"{item['temperature']}<br/>"
            f"Ghi chú: {item['note'] or '—'}"
        )

        rows.append([
            Paragraph(detail, normal),
            str(item["quantity"]),
            money(item["unit_price"]),
            money(item["line_total"])
        ])

    table = Table(
        rows,
        colWidths=[
            94 * mm,
            12 * mm,
            32 * mm,
            35 * mm
        ],
        repeatRows=1
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eee9")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#203b35")),
        ("FONTNAME", (0, 0), (-1, 0), font_bold),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d9dfd9")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))

    story += [
        table,
        Spacer(1, 5 * mm)
    ]

    summary = [
        ["Tổng tiền hàng", money(order["subtotal"])],
        ["Giảm giá", "-" + money(order["discount_amount"])],
        ["Phụ thu", money(order["surcharge"])],
        [
            f"VAT ({order['vat_percent']:g}%)",
            money(order["vat_amount"])
        ],
        ["TỔNG THANH TOÁN", money(order["total"])],
        ["Khách đưa", money(order["received"])],
        ["Tiền thừa", money(order["change_amount"])],
        ["Phương thức", order["payment_method"]],
    ]

    summary_table = Table(
        summary,
        colWidths=[120 * mm, 53 * mm]
    )

    summary_table.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, -1), font_regular),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEABOVE", (0, 4), (-1, 4), 0.8, colors.HexColor("#203b35")),
        ("FONTNAME", (0, 4), (-1, 4), font_bold),
        ("FONTSIZE", (0, 4), (-1, 4), 12),
        ("TEXTCOLOR", (0, 4), (-1, 4), colors.HexColor("#203b35")),
    ]))

    story += [
        summary_table,
        Spacer(1, 5 * mm)
    ]

    if order["order_note"]:
        story.append(
            Paragraph(
                f"Ghi chú đơn hàng: {order['order_note']}",
                normal
            )
        )

    story += [
        Spacer(1, 8 * mm),
        Paragraph(
            "<b>Cảm ơn quý khách và hẹn gặp lại!</b>",
            center
        )
    ]

    doc.build(story)
    buffer.seek(0)

    return buffer.getvalue()


# =========================================================
# 8. THANH ĐIỀU HƯỚNG
# =========================================================

with st.sidebar:
    st.markdown("## ☕ MỘC POS")
    st.caption("Quản lý bán hàng đơn giản")

    page = st.radio(
        "ĐIỀU HƯỚNG",
        [
            "Bán hàng",
            "Sản phẩm & topping",
            "Lịch sử hóa đơn",
            "Báo cáo",
            "Cài đặt quán"
        ],
        label_visibility="visible"
    )

    st.divider()
    st.caption("Phiên bản MVP · SQLite")
    st.caption(f"Database: {Path(DB_PATH).name}")


# =========================================================
# 9. TRANG BÁN HÀNG
# =========================================================

if page == "Bán hàng":

    st.markdown("""
    <div class="hero">
        <h1>Điều gì sẽ lên đơn hôm nay?</h1>
        <p>Chọn món · Tùy chỉnh · Kiểm tra bill · Thanh toán</p>
    </div>
    """, unsafe_allow_html=True)

    products = read_products()
    toppings_df = read_toppings()

    col_menu, col_cart = st.columns(
        [1.45, 1],
        gap="large"
    )

    # -----------------------------------------------------
    # KHU VỰC THỰC ĐƠN
    # -----------------------------------------------------

    with col_menu:
        st.subheader("🧋 Thực đơn")

        search = st.text_input(
            "Tìm món",
            placeholder="Nhập tên sản phẩm..."
        )

        category_options = ["Tất cả"] + CATEGORIES

        category = st.selectbox(
            "Danh mục",
            category_options
        )

        filtered = products.copy()

        if search:
            filtered = filtered[
                filtered["name"].str.contains(
                    search,
                    case=False,
                    na=False
                )
            ]

        if category != "Tất cả":
            filtered = filtered[
                filtered["category"] == category
            ]

        if filtered.empty:
            st.info("Không tìm thấy sản phẩm phù hợp.")

        else:
            for _, product in filtered.iterrows():

                with st.container(border=True):
                    p1, p2 = st.columns([3, 1])

                    with p1:
                        st.markdown(
                            f"**{product['name']}**"
                        )

                        st.caption(
                            f"{product['category']} · "
                            f"{money(product['price'])}"
                        )

                    with p2:
                        if st.button(
                            "＋ Thêm",
                            key=f"add_{product['id']}",
                            use_container_width=True
                        ):
                            st.session_state.selected_product = int(
                                product["id"]
                            )
                            st.rerun()

        # -------------------------------------------------
        # TÙY CHỈNH MÓN
        # -------------------------------------------------

        if "selected_product" in st.session_state:

            selected = products[
                products["id"] == st.session_state.selected_product
            ]

            if not selected.empty:

                p = selected.iloc[0]

                st.divider()
                st.markdown(
                    f"#### Tùy chỉnh: {p['name']}"
                )

                with st.form(
                    "customize_product",
                    clear_on_submit=True
                ):
                    c1, c2, c3 = st.columns(3)

                    size = c1.selectbox(
                        "Size",
                        list(SIZES.keys()),
                        index=0
                    )

                    sugar = c2.selectbox(
                        "Đường",
                        ["0%", "25%", "50%", "75%", "100%"],
                        index=2
                    )

                    ice = c3.selectbox(
                        "Đá",
                        [
                            "Không đá",
                            "Ít đá",
                            "Bình thường",
                            "Nhiều đá"
                        ],
                        index=2
                    )

                    temperature = st.radio(
                        "Nhiệt độ",
                        ["Lạnh", "Nóng"],
                        horizontal=True
                    )

                    topping_choices = {
                        f"{r['name']} (+{money(r['price'])})": (
                            r["name"],
                            int(r["price"])
                        )
                        for _, r in toppings_df.iterrows()
                    }

                    chosen_labels = st.multiselect(
                        "Topping",
                        list(topping_choices.keys())
                    )

                    qty = st.number_input(
                        "Số lượng",
                        min_value=1,
                        max_value=99,
                        value=1,
                        step=1
                    )

                    item_note = st.text_input(
                        "Ghi chú món",
                        placeholder="Ví dụ: ít ngọt, không đá..."
                    )

                    submitted = st.form_submit_button(
                        "Thêm vào giỏ hàng",
                        type="primary",
                        use_container_width=True
                    )

                    if submitted:

                        chosen = [
                            topping_choices[x]
                            for x in chosen_labels
                        ]

                        topping_price = sum(
                            x[1] for x in chosen
                        )

                        size_price = SIZES[size]

                        unit = (
                            int(p["price"])
                            + size_price
                            + topping_price
                        )

                        item = {
                            "key": uuid.uuid4().hex[:10],
                            "product_id": int(p["id"]),
                            "name": p["name"],
                            "category": p["category"],
                            "base_price": int(p["price"]),
                            "size": size,
                            "size_price": size_price,
                            "toppings": [x[0] for x in chosen],
                            "toppings_price": topping_price,
                            "sugar": sugar,
                            "ice": ice,
                            "temperature": temperature,
                            "quantity": int(qty),
                            "unit_price": unit,
                            "line_total": unit * int(qty),
                            "note": item_note.strip()
                        }

                        st.session_state.cart.append(item)

                        del st.session_state.selected_product

                        st.success(
                            "Đã thêm món vào giỏ hàng."
                        )

                        st.rerun()

    # -----------------------------------------------------
    # KHU VỰC GIỎ HÀNG VÀ THANH TOÁN
    # -----------------------------------------------------

    with col_cart:

        st.subheader("🧾 Giỏ hàng")

        if not st.session_state.cart:

            st.info(
                "Chưa có món nào. "
                "Hãy chọn sản phẩm từ thực đơn."
            )

        else:

            for idx, item in enumerate(
                st.session_state.cart
            ):

                with st.container(border=True):

                    head1, head2 = st.columns([4, 1])

                    head1.markdown(
                        f"**{idx + 1}. {item['name']} · "
                        f"Size {item['size']}**"
                    )

                    if head2.button(
                        "🗑️",
                        key=f"remove_{item['key']}",
                        help="Xóa món"
                    ):
                        st.session_state.cart.pop(idx)
                        st.rerun()

                    st.caption(
                        f"Topping: "
                        f"{', '.join(item['toppings']) if item['toppings'] else 'Không'}"
                        f" · Đường {item['sugar']}"
                        f" · {item['ice']}"
                        f" · {item['temperature']}"
                    )

                    if item["note"]:
                        st.caption(
                            f"Ghi chú: {item['note']}"
                        )

                    qcol, pricecol = st.columns([1, 2])

                    new_qty = qcol.number_input(
                        "SL",
                        min_value=1,
                        max_value=99,
                        value=int(item["quantity"]),
                        key=f"qty_{item['key']}"
                    )

                    item["quantity"] = int(new_qty)

                    item["line_total"] = (
                        item["unit_price"] * item["quantity"]
                    )

                    pricecol.markdown(
                        f"**{money(item['line_total'])}**"
                    )

            st.markdown(
                f"**Tạm tính: {money(cart_subtotal(st.session_state.cart))}**"
            )

            if st.button(
                "Xóa toàn bộ giỏ hàng",
                use_container_width=True
            ):
                st.session_state.confirm_clear = True

            if st.session_state.confirm_clear:

                st.warning(
                    "Bạn có chắc chắn muốn xóa toàn bộ món trong giỏ?"
                )

                yes, no = st.columns(2)

                if yes.button(
                    "Xác nhận xóa",
                    type="primary",
                    use_container_width=True
                ):
                    st.session_state.cart = []
                    st.session_state.confirm_clear = False
                    st.rerun()

                if no.button(
                    "Giữ lại",
                    use_container_width=True
                ):
                    st.session_state.confirm_clear = False
                    st.rerun()

        # -------------------------------------------------
        # THANH TOÁN
        # -------------------------------------------------

        st.divider()
        st.subheader("💳 Thanh toán")

        subtotal = cart_subtotal(
            st.session_state.cart
        )

        discount_type = st.selectbox(
            "Loại giảm giá",
            ["Không giảm", "Phần trăm", "Số tiền"]
        )

        discount_value = 0.0

        if discount_type == "Phần trăm":

            discount_value = st.number_input(
                "Giảm (%)",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                step=1.0
            )

        elif discount_type == "Số tiền":

            discount_value = st.number_input(
                "Giảm (VND)",
                min_value=0,
                value=0,
                step=5000
            )

        surcharge = st.number_input(
            "Phụ thu (VND)",
            min_value=0,
            value=0,
            step=1000
        )

        vat_enabled = st.checkbox(
            "Áp dụng VAT",
            value=False
        )

        vat_percent = st.number_input(
            "VAT (%)",
            min_value=0.0,
            max_value=100.0,
            value=8.0,
            step=1.0,
            disabled=not vat_enabled
        )

        totals = calculate_totals(
            subtotal,
            discount_type,
            discount_value,
            surcharge,
            vat_percent if vat_enabled else 0
        )

        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">TỔNG THANH TOÁN</div>
            <div class="metric-value">
                {money(totals['total'])}
            </div>
            <div class="small-muted">
                Tiền hàng {money(subtotal)}
                · Giảm {money(totals['discount'])}
                · Phụ thu {money(totals['surcharge'])}
                · VAT {money(totals['vat'])}
            </div>
        </div>
        """, unsafe_allow_html=True)

        with st.form("checkout_form"):

            customer_name = st.text_input(
                "Tên khách hàng (không bắt buộc)"
            )

            customer_phone = st.text_input(
                "Số điện thoại (không bắt buộc)"
            )

            staff = st.text_input(
                "Nhân viên",
                value="Thu ngân"
            )

            order_note = st.text_area(
                "Ghi chú đơn hàng",
                placeholder="Ví dụ: giao tại bàn..."
            )

            payment_method = st.selectbox(
                "Phương thức thanh toán",
                PAYMENT_METHODS
            )

            received = st.number_input(
                "Tiền khách đưa (VND)",
                min_value=0,
                value=int(totals["total"]),
                step=1000
            )

            change_preview = max(
                0,
                int(received) - totals["total"]
            )

            st.caption(
                f"Tiền thừa dự kiến: **{money(change_preview)}**"
            )

            checkout = st.form_submit_button(
                "✓ XÁC NHẬN THANH TOÁN & LƯU HÓA ĐƠN",
                type="primary",
                use_container_width=True
            )

            if checkout:

                if not st.session_state.cart:

                    st.error(
                        "Không thể thanh toán vì giỏ hàng đang trống."
                    )

                elif received < totals["total"]:

                    st.error(
                        f"Khách còn thiếu "
                        f"{money(totals['total'] - received)}."
                    )

                else:

                    try:
                        order_id = save_order(
                            st.session_state.cart,
                            customer_name,
                            customer_phone,
                            staff,
                            order_note,
                            totals,
                            discount_type,
                            discount_value,
                            vat_percent if vat_enabled else 0,
                            int(received),
                            payment_method
                        )

                        st.session_state.last_order_id = order_id
                        st.session_state.cart = []

                        st.success(
                            "Thanh toán thành công. "
                            "Hóa đơn đã được lưu."
                        )

                        st.rerun()

                    except Exception as exc:
                        st.error(
                            f"Không thể lưu hóa đơn: {exc}"
                        )

    # -----------------------------------------------------
    # HIỂN THỊ HÓA ĐƠN VỪA TẠO
    # -----------------------------------------------------

    if st.session_state.last_order_id:

        order = get_order(
            st.session_state.last_order_id
        )

        if order:

            st.divider()
            st.subheader("✅ Hóa đơn vừa tạo")

            st.success(
                f"Mã hóa đơn: {order['invoice_code']} "
                f"· Tổng thanh toán: {money(order['total'])}"
            )

            items = read_order_items(
                order["id"]
            ).to_dict("records")

            shop_name = st.session_state.get(
                "shop_name",
                "MỘC COFFEE & TEA"
            )

            shop_address = st.session_state.get(
                "shop_address",
                ""
            )

            shop_phone = st.session_state.get(
                "shop_phone",
                ""
            )

            pdf = build_receipt_pdf(
                order,
                items,
                shop_name,
                shop_address,
                shop_phone
            )

            st.download_button(
                "⬇ Tải hóa đơn PDF",
                data=pdf,
                file_name=f"{order['invoice_code']}.pdf",
                mime="application/pdf",
                use_container_width=True
            )

            with st.expander("Xem chi tiết hóa đơn"):

                st.markdown(f"**{shop_name}**")

                st.caption(
                    f"{order['invoice_code']} · "
                    f"{order['created_at'].replace('T', ' ')}"
                )

                for item in items:

                    st.write(
                        f"- {item['product_name']} "
                        f"x{item['quantity']} · "
                        f"{money(item['line_total'])}"
                    )

                    st.caption(
                        f"Size {item['size']} · "
                        f"Topping: {item['toppings_text']} · "
                        f"Ghi chú: {item['note'] or '—'}"
                    )

                st.markdown(
                    f"### Tổng thanh toán: {money(order['total'])}"
                )


# =========================================================
# 10. QUẢN LÝ SẢN PHẨM VÀ TOPPING
# =========================================================

elif page == "Sản phẩm & topping":

    st.markdown("""
    <div class="hero">
        <h1>Quản lý thực đơn</h1>
        <p>Thêm, cập nhật hoặc ẩn sản phẩm và topping</p>
    </div>
    """, unsafe_allow_html=True)

    tab_products, tab_toppings = st.tabs(
        ["Sản phẩm", "Topping"]
    )

    # -----------------------------------------------------
    # QUẢN LÝ SẢN PHẨM
    # -----------------------------------------------------

    with tab_products:

        df = read_products(active_only=False)

        st.dataframe(
            df[
                ["id", "name", "category", "price", "active"]
            ].rename(columns={
                "id": "ID",
                "name": "Tên sản phẩm",
                "category": "Danh mục",
                "price": "Giá (VND)",
                "active": "Đang bán"
            }),
            use_container_width=True,
            hide_index=True
        )

        with st.expander("＋ Thêm sản phẩm"):

            with st.form("add_product"):

                name = st.text_input(
                    "Tên sản phẩm"
                )

                cat = st.selectbox(
                    "Danh mục",
                    CATEGORIES
                )

                price = st.number_input(
                    "Giá bán (VND)",
                    min_value=0,
                    value=30000,
                    step=1000
                )

                add = st.form_submit_button(
                    "Thêm sản phẩm",
                    type="primary"
                )

                if add:

                    if not name.strip():

                        st.error(
                            "Vui lòng nhập tên sản phẩm."
                        )

                    else:

                        with get_conn() as conn:
                            conn.execute(
                                """
                                INSERT INTO products(
                                    name,
                                    category,
                                    price,
                                    created_at
                                )
                                VALUES (?, ?, ?, ?)
                                """,
                                (
                                    name.strip(),
                                    cat,
                                    int(price),
                                    datetime.now().isoformat(
                                        timespec="seconds"
                                    )
                                )
                            )

                        st.success(
                            "Đã thêm sản phẩm."
                        )

                        st.rerun()

        with st.expander("✎ Sửa hoặc xóa sản phẩm"):

            if not df.empty:

                ids = df["id"].tolist()

                selected_id = st.selectbox(
                    "Chọn sản phẩm",
                    ids,
                    format_func=lambda x:
                        f"#{x} · {df[df.id == x].iloc[0]['name']}"
                )

                selected_row = df[
                    df.id == selected_id
                ].iloc[0]

                with st.form("edit_product"):

                    new_name = st.text_input(
                        "Tên",
                        value=selected_row["name"]
                    )

                    new_cat = st.selectbox(
                        "Danh mục",
                        CATEGORIES,
                        index=(
                            CATEGORIES.index(selected_row["category"])
                            if selected_row["category"] in CATEGORIES
                            else 0
                        )
                    )

                    new_price = st.number_input(
                        "Giá",
                        min_value=0,
                        value=int(selected_row["price"]),
                        step=1000
                    )

                    active = st.checkbox(
                        "Đang kinh doanh",
                        value=bool(selected_row["active"])
                    )

                    save = st.form_submit_button(
                        "Lưu thay đổi"
                    )

                    if save:

                        if not new_name.strip():

                            st.error(
                                "Tên sản phẩm không được để trống."
                            )

                        else:

                            with get_conn() as conn:
                                conn.execute(
                                    """
                                    UPDATE products
                                    SET name = ?,
                                        category = ?,
                                        price = ?,
                                        active = ?
                                    WHERE id = ?
                                    """,
                                    (
                                        new_name.strip(),
                                        new_cat,
                                        int(new_price),
                                        int(active),
                                        int(selected_id)
                                    )
                                )

                            st.success(
                                "Đã cập nhật."
                            )

                            st.rerun()

                if st.button(
                    "Xóa vĩnh viễn sản phẩm",
                    key="delete_product"
                ):

                    with get_conn() as conn:
                        conn.execute(
                            "DELETE FROM products WHERE id = ?",
                            (int(selected_id),)
                        )

                    st.warning(
                        "Đã xóa sản phẩm. "
                        "Hóa đơn cũ vẫn giữ tên món đã bán."
                    )

                    st.rerun()

    # -----------------------------------------------------
    # QUẢN LÝ TOPPING
    # -----------------------------------------------------

    with tab_toppings:

        tdf = read_toppings(active_only=False)

        st.dataframe(
            tdf[
                ["id", "name", "price", "active"]
            ].rename(columns={
                "id": "ID",
                "name": "Topping",
                "price": "Giá (VND)",
                "active": "Đang bán"
            }),
            use_container_width=True,
            hide_index=True
        )

        with st.expander("＋ Thêm topping"):

            with st.form("add_topping"):

                tname = st.text_input(
                    "Tên topping"
                )

                tprice = st.number_input(
                    "Giá topping (VND)",
                    min_value=0,
                    value=7000,
                    step=1000
                )

                tadd = st.form_submit_button(
                    "Thêm topping"
                )

                if tadd:

                    if not tname.strip():

                        st.error(
                            "Vui lòng nhập tên topping."
                        )

                    else:

                        try:
                            with get_conn() as conn:
                                conn.execute(
                                    """
                                    INSERT INTO toppings(name, price)
                                    VALUES (?, ?)
                                    """,
                                    (
                                        tname.strip(),
                                        int(tprice)
                                    )
                                )

                            st.success(
                                "Đã thêm topping."
                            )

                            st.rerun()

                        except sqlite3.IntegrityError:

                            st.error(
                                "Tên topping đã tồn tại."
                            )

        with st.expander("Sửa topping"):

            if not tdf.empty:

                tid = st.selectbox(
                    "Chọn topping",
                    tdf.id.tolist(),
                    format_func=lambda x:
                        f"#{x} · {tdf[tdf.id == x].iloc[0]['name']}"
                )

                tr = tdf[
                    tdf.id == tid
                ].iloc[0]

                with st.form("edit_topping"):

                    tn = st.text_input(
                        "Tên",
                        value=tr["name"]
                    )

                    tp = st.number_input(
                        "Giá",
                        min_value=0,
                        value=int(tr["price"]),
                        step=1000
                    )

                    ta = st.checkbox(
                        "Đang bán",
                        value=bool(tr["active"])
                    )

                    ts = st.form_submit_button(
                        "Lưu topping"
                    )

                    if ts:

                        try:
                            with get_conn() as conn:
                                conn.execute(
                                    """
                                    UPDATE toppings
                                    SET name = ?,
                                        price = ?,
                                        active = ?
                                    WHERE id = ?
                                    """,
                                    (
                                        tn.strip(),
                                        int(tp),
                                        int(ta),
                                        int(tid)
                                    )
                                )

                            st.success(
                                "Đã cập nhật topping."
                            )

                            st.rerun()

                        except sqlite3.IntegrityError:

                            st.error(
                                "Tên topping đã tồn tại."
                            )

                if st.button(
                    "Xóa topping",
                    key="delete_topping"
                ):

                    with get_conn() as conn:
                        conn.execute(
                            "DELETE FROM toppings WHERE id = ?",
                            (int(tid),)
                        )

                    st.rerun()


# =========================================================
# 11. LỊCH SỬ HÓA ĐƠN
# =========================================================

elif page == "Lịch sử hóa đơn":

    st.markdown("""
    <div class="hero">
        <h1>Lịch sử hóa đơn</h1>
        <p>Tra cứu đơn hàng đã thanh toán</p>
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3 = st.columns([1, 1, 1])

    keyword = c1.text_input(
        "Mã hóa đơn"
    )

    start_date = c2.date_input(
        "Từ ngày",
        value=date.today() - timedelta(days=30)
    )

    end_date = c3.date_input(
        "Đến ngày",
        value=date.today()
    )

    with get_conn() as conn:
        df = pd.read_sql_query(
            """
            SELECT *
            FROM orders
            WHERE date(created_at) BETWEEN ? AND ?
            ORDER BY id DESC
            """,
            conn,
            params=(
                start_date.isoformat(),
                end_date.isoformat()
            )
        )

    if keyword:
        df = df[
            df["invoice_code"].str.contains(
                keyword,
                case=False,
                na=False
            )
        ]

    if df.empty:

        st.info(
            "Không có hóa đơn phù hợp trong khoảng thời gian này."
        )

    else:

        display = df[
            [
                "invoice_code",
                "created_at",
                "customer_name",
                "total",
                "payment_method",
                "status"
            ]
        ].copy()

        display.columns = [
            "Mã hóa đơn",
            "Thời gian",
            "Khách hàng",
            "Tổng tiền",
            "Thanh toán",
            "Trạng thái"
        ]

        st.dataframe(
            display,
            use_container_width=True,
            hide_index=True
        )

        codes = df["invoice_code"].tolist()

        chosen_code = st.selectbox(
            "Xem chi tiết hóa đơn",
            codes
        )

        row = df[
            df.invoice_code == chosen_code
        ].iloc[0]

        order = dict(row)

        items = read_order_items(
            int(order["id"])
        )

        st.markdown(
            f"### {chosen_code} · {money(order['total'])}"
        )

        st.dataframe(
            items[
                [
                    "product_name",
                    "size",
                    "toppings_text",
                    "quantity",
                    "unit_price",
                    "line_total",
                    "note"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        pdf = build_receipt_pdf(
            order,
            items.to_dict("records"),
            st.session_state.get(
                "shop_name",
                "MỘC COFFEE & TEA"
            ),
            st.session_state.get(
                "shop_address",
                ""
            ),
            st.session_state.get(
                "shop_phone",
                ""
            )
        )

        st.download_button(
            "Tải lại hóa đơn PDF",
            pdf,
            file_name=f"{chosen_code}.pdf",
            mime="application/pdf"
        )


# =========================================================
# 12. BÁO CÁO DOANH THU
# =========================================================

elif page == "Báo cáo":

    st.markdown("""
    <div class="hero">
        <h1>Báo cáo kinh doanh</h1>
        <p>Số liệu lấy từ các hóa đơn đã lưu, không sử dụng dữ liệu mẫu</p>
    </div>
    """, unsafe_allow_html=True)

    period = st.selectbox(
        "Khoảng thời gian",
        [
            "Hôm nay",
            "7 ngày gần nhất",
            "Tháng này",
            "Tất cả"
        ]
    )

    today = date.today()

    if period == "Hôm nay":
        start = today

    elif period == "7 ngày gần nhất":
        start = today - timedelta(days=6)

    elif period == "Tháng này":
        start = today.replace(day=1)

    else:
        start = date(2000, 1, 1)

    with get_conn() as conn:
        report = pd.read_sql_query(
            """
            SELECT *
            FROM orders
            WHERE date(created_at) >= ?
              AND status = 'Đã thanh toán'
            ORDER BY created_at
            """,
            conn,
            params=(start.isoformat(),)
        )

    if report.empty:

        st.info(
            "Chưa có hóa đơn trong khoảng thời gian đã chọn. "
            "Hãy tạo đơn hàng để xem báo cáo."
        )

    else:

        revenue = int(
            report["total"].sum()
        )

        count = len(report)

        avg = int(
            revenue / count
        ) if count else 0

        m1, m2, m3 = st.columns(3)

        for col, label, value in [
            (m1, "Doanh thu", money(revenue)),
            (m2, "Số hóa đơn", f"{count:,}"),
            (m3, "Giá trị trung bình", money(avg))
        ]:

            col.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-label">{label}</div>
                    <div class="metric-value">{value}</div>
                </div>
                """,
                unsafe_allow_html=True
            )

        report["Ngày"] = (
            pd.to_datetime(report["created_at"])
            .dt.date
            .astype(str)
        )

        daily = report.groupby(
            "Ngày",
            as_index=False
        )["total"].sum()

        daily.columns = [
            "Ngày",
            "Doanh thu"
        ]

        st.subheader(
            "Doanh thu theo ngày"
        )

        st.bar_chart(
            daily.set_index("Ngày")
        )

        st.subheader(
            "Phương thức thanh toán"
        )

        payment = report.groupby(
            "payment_method",
            as_index=False
        )["total"].sum()

        payment.columns = [
            "Phương thức",
            "Doanh thu"
        ]

        st.dataframe(
            payment,
            use_container_width=True,
            hide_index=True
        )

        st.subheader(
            "Hóa đơn trong kỳ"
        )

        st.dataframe(
            report[
                [
                    "invoice_code",
                    "created_at",
                    "total",
                    "payment_method"
                ]
            ].rename(columns={
                "invoice_code": "Mã hóa đơn",
                "created_at": "Thời gian",
                "total": "Tổng tiền",
                "payment_method": "Thanh toán"
            }),
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# 13. CÀI ĐẶT QUÁN
# =========================================================

elif page == "Cài đặt quán":

    st.markdown("""
    <div class="hero">
        <h1>Thông tin cửa hàng</h1>
        <p>Thông tin được hiển thị trên hóa đơn PDF</p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("shop_settings"):

        shop_name = st.text_input(
            "Tên quán",
            value=st.session_state.get(
                "shop_name",
                "MỘC COFFEE & TEA"
            )
        )

        shop_address = st.text_input(
            "Địa chỉ",
            value=st.session_state.get(
                "shop_address",
                ""
            )
        )

        shop_phone = st.text_input(
            "Số điện thoại",
            value=st.session_state.get(
                "shop_phone",
                ""
            )
        )

        saved = st.form_submit_button(
            "Lưu thông tin cửa hàng",
            type="primary"
        )

        if saved:

            st.session_state.shop_name = (
                shop_name.strip() or "CỬA HÀNG"
            )

            st.session_state.shop_address = (
                shop_address.strip()
            )

            st.session_state.shop_phone = (
                shop_phone.strip()
            )

            st.success(
                "Đã lưu thông tin cho phiên ứng dụng hiện tại."
            )

    st.info(
        "Bản MVP lưu cài đặt cửa hàng trong phiên ứng dụng hiện tại. "
        "Dữ liệu sản phẩm và hóa đơn được lưu trong SQLite."
    )

    st.markdown(
        "**Đường dẫn database hiện tại:**"
    )

    st.code(
        str(Path(DB_PATH).resolve())
    )


# =========================================================
# 14. CHÂN TRANG
# =========================================================

st.sidebar.divider()
st.sidebar.caption("Mộc POS · Mini Point of Sale")
