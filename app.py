
# -*- coding: utf-8 -*-

import os
import io
import html
import uuid
import sqlite3
from datetime import datetime, date, timedelta

import pandas as pd
import streamlit as st

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

# =====================================================
# 1. CẤU HÌNH
# =====================================================

st.set_page_config(
    page_title="Mộc POS",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = os.getenv("POS_DB_PATH", "pos.db")

CATEGORIES = [
    "Nước uống",
    "Bánh",
    "Đồ ăn nhẹ",
    "Khác"
]

DRINK_SIZES = {
    "S": 0,
    "M": 5000,
    "L": 10000
}

PAYMENT_METHODS = [
    "Tiền mặt",
    "Chuyển khoản",
    "Thẻ",
    "Khác"
]

# =====================================================
# 2. GIAO DIỆN
# =====================================================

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
    color: white !important;
}

.hero {
    background: linear-gradient(115deg,#203b35,#42665a);
    color: white;
    padding: 25px;
    border-radius: 16px;
    margin-bottom: 20px;
}

.hero h1 {
    color: white;
    margin: 0;
    font-size: 27px;
}

.hero p {
    color: #e1ebe5;
    margin-bottom: 0;
}

.metric-card {
    background: white;
    border: 1px solid #e5e8e1;
    border-radius: 14px;
    padding: 17px;
}

.metric-label {
    color: #68736c;
    font-size: 12px;
}

.metric-value {
    color: #203b35;
    font-size: 23px;
    font-weight: 800;
}

.product-card {
    background: white;
    border: 1px solid #e5e8e1;
    border-radius: 13px;
    padding: 10px;
    margin-bottom: 10px;
}

div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: #315b4d;
    border-color: #315b4d;
    border-radius: 10px;
}

div[data-testid="stButton"] button,
div[data-testid="stFormSubmitButton"] button {
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


# =====================================================
# 3. HÀM CƠ BẢN
# =====================================================

def money(value):
    return f"{int(value or 0):,}".replace(",", ".") + " đ"


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_column(conn, table, column, definition):
    columns = [
        row["name"]
        for row in conn.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    ]

    if column not in columns:
        conn.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def save_uploaded_image(uploaded_file):
    if uploaded_file is None:
        return None

    allowed = [
        "image/jpeg",
        "image/png",
        "image/webp"
    ]

    if uploaded_file.type not in allowed:
        raise ValueError("Chỉ hỗ trợ ảnh JPG, PNG hoặc WEBP.")

    if uploaded_file.size > 5 * 1024 * 1024:
        raise ValueError("Ảnh không được vượt quá 5 MB.")

    return uploaded_file.getvalue()


def display_product_image(image_data, category, width="stretch"):
    if image_data:
        st.image(bytes(image_data), width=width)
    else:
        icons = {
            "Nước uống": "🥤",
            "Bánh": "🍰",
            "Đồ ăn nhẹ": "🍟",
            "Khác": "🛍️"
        }

        st.markdown(
            f"""
            <div style="
                background:#edf1eb;
                border-radius:12px;
                padding:25px;
                text-align:center;
                font-size:45px;
            ">
                {icons.get(category, "🛍️")}
            </div>
            """,
            unsafe_allow_html=True
        )


# =====================================================
# 4. DATABASE
# =====================================================

def init_db():

    with get_conn() as conn:

        conn.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL DEFAULT 0,
            active INTEGER DEFAULT 1,
            image_data BLOB
        );

        CREATE TABLE IF NOT EXISTS toppings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            price INTEGER DEFAULT 0,
            active INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_code TEXT UNIQUE,
            created_at TEXT,
            customer_name TEXT,
            customer_phone TEXT,
            staff TEXT,
            note TEXT,
            subtotal INTEGER DEFAULT 0,
            discount_type TEXT,
            discount_value REAL DEFAULT 0,
            discount_amount INTEGER DEFAULT 0,
            surcharge INTEGER DEFAULT 0,
            vat_percent REAL DEFAULT 0,
            vat_amount INTEGER DEFAULT 0,
            total INTEGER DEFAULT 0,
            received INTEGER DEFAULT 0,
            change_amount INTEGER DEFAULT 0,
            payment_method TEXT
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            product_name TEXT,
            category TEXT,
            size TEXT,
            size_price INTEGER DEFAULT 0,
            toppings TEXT,
            toppings_price INTEGER DEFAULT 0,
            sugar TEXT,
            ice TEXT,
            temperature TEXT,
            quantity INTEGER DEFAULT 1,
            unit_price INTEGER DEFAULT 0,
            line_total INTEGER DEFAULT 0,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        );
        """)

        # Bổ sung các cột còn thiếu nếu database cũ tồn tại.

        product_columns = {
            "image_data": "BLOB",
            "active": "INTEGER DEFAULT 1"
        }

        order_columns = {
            "invoice_code": "TEXT",
            "created_at": "TEXT",
            "customer_name": "TEXT",
            "customer_phone": "TEXT",
            "staff": "TEXT",
            "note": "TEXT",
            "subtotal": "INTEGER DEFAULT 0",
            "discount_type": "TEXT",
            "discount_value": "REAL DEFAULT 0",
            "discount_amount": "INTEGER DEFAULT 0",
            "surcharge": "INTEGER DEFAULT 0",
            "vat_percent": "REAL DEFAULT 0",
            "vat_amount": "INTEGER DEFAULT 0",
            "total": "INTEGER DEFAULT 0",
            "received": "INTEGER DEFAULT 0",
            "change_amount": "INTEGER DEFAULT 0",
            "payment_method": "TEXT"
        }

        item_columns = {
            "product_name": "TEXT",
            "category": "TEXT",
            "size": "TEXT",
            "size_price": "INTEGER DEFAULT 0",
            "toppings": "TEXT",
            "toppings_price": "INTEGER DEFAULT 0",
            "sugar": "TEXT",
            "ice": "TEXT",
            "temperature": "TEXT",
            "quantity": "INTEGER DEFAULT 1",
            "unit_price": "INTEGER DEFAULT 0",
            "line_total": "INTEGER DEFAULT 0",
            "note": "TEXT"
        }

        for column, definition in product_columns.items():
            ensure_column(conn, "products", column, definition)

        for column, definition in order_columns.items():
            ensure_column(conn, "orders", column, definition)

        for column, definition in item_columns.items():
            ensure_column(conn, "order_items", column, definition)

        # Chuyển danh mục cũ sang danh mục mới.

        conn.execute("""
            UPDATE products
            SET category = 'Nước uống'
            WHERE category IN (
                'Trà sữa',
                'Trà trái cây',
                'Cà phê',
                'Đá xay'
            )
        """)

        conn.execute("""
            UPDATE products
            SET category = 'Bánh'
            WHERE category = 'Bánh ngọt'
        """)

        # Thêm sản phẩm mẫu nếu chưa có sản phẩm.

        count = conn.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]

        if count == 0:

            samples = [
                ("Trà sữa truyền thống", "Nước uống", 30000),
                ("Trà sữa matcha", "Nước uống", 35000),
                ("Trà đào cam sả", "Nước uống", 35000),
                ("Trà vải", "Nước uống", 32000),
                ("Bạc xỉu", "Nước uống", 29000),
                ("Cà phê sữa", "Nước uống", 27000),
                ("Matcha đá xay", "Nước uống", 45000),
                ("Chocolate đá xay", "Nước uống", 45000),

                ("Bánh tiramisu", "Bánh", 42000),
                ("Croissant bơ", "Bánh", 30000),
                ("Cheesecake", "Bánh", 45000),
                ("Bánh mousse chocolate", "Bánh", 40000),

                ("Khoai tây chiên", "Đồ ăn nhẹ", 35000),
                ("Sandwich gà", "Đồ ăn nhẹ", 39000),
                ("Gà viên chiên", "Đồ ăn nhẹ", 35000),
                ("Xúc xích chiên", "Đồ ăn nhẹ", 25000)
            ]

            conn.executemany("""
                INSERT INTO products(name, category, price)
                VALUES (?, ?, ?)
            """, samples)

        topping_count = conn.execute(
            "SELECT COUNT(*) FROM toppings"
        ).fetchone()[0]

        if topping_count == 0:

            toppings = [
                ("Trân châu đen", 7000),
                ("Trân châu trắng", 7000),
                ("Thạch trái cây", 6000),
                ("Pudding trứng", 8000),
                ("Kem cheese", 10000),
                ("Shot espresso", 10000)
            ]

            conn.executemany("""
                INSERT INTO toppings(name, price)
                VALUES (?, ?)
            """, toppings)

        defaults = {
            "shop_name": "MỘC COFFEE & TEA",
            "shop_address": "",
            "shop_phone": ""
        }

        for key, value in defaults.items():
            conn.execute("""
                INSERT OR IGNORE INTO settings(
                    setting_key, setting_value
                )
                VALUES (?, ?)
            """, (key, value))


init_db()


# =====================================================
# 5. ĐỌC VÀ LƯU DỮ LIỆU
# =====================================================

def get_products(active_only=True):

    with get_conn() as conn:

        sql = "SELECT * FROM products"

        if active_only:
            sql += " WHERE active = 1"

        return pd.read_sql_query(
            sql + " ORDER BY category, name",
            conn
        )


def get_toppings(active_only=True):

    with get_conn() as conn:

        sql = "SELECT * FROM toppings"

        if active_only:
            sql += " WHERE active = 1"

        return pd.read_sql_query(
            sql + " ORDER BY name",
            conn
        )


def get_setting(key, default=""):

    with get_conn() as conn:

        row = conn.execute(
            "SELECT setting_value FROM settings WHERE setting_key=?",
            (key,)
        ).fetchone()

        return row["setting_value"] if row else default


def save_setting(key, value):

    with get_conn() as conn:

        conn.execute("""
            INSERT INTO settings(setting_key, setting_value)
            VALUES (?, ?)
            ON CONFLICT(setting_key)
            DO UPDATE SET setting_value=excluded.setting_value
        """, (key, value))


def get_order(order_id):

    with get_conn() as conn:

        row = conn.execute(
            "SELECT * FROM orders WHERE id=?",
            (order_id,)
        ).fetchone()

        return dict(row) if row else None


def get_order_items(order_id):

    with get_conn() as conn:

        return pd.read_sql_query(
            "SELECT * FROM order_items WHERE order_id=?",
            conn,
            params=(order_id,)
        )


# =====================================================
# 6. GIỎ HÀNG
# =====================================================

if "cart" not in st.session_state:
    st.session_state.cart = []

if "last_order_id" not in st.session_state:
    st.session_state.last_order_id = None


# =====================================================
# 7. TÍNH TIỀN
# =====================================================

def calculate_total(
    subtotal,
    discount_type,
    discount_value,
    surcharge,
    vat_percent
):

    subtotal = max(0, int(subtotal))

    if discount_type == "Phần trăm":

        discount = round(
            subtotal * min(max(discount_value, 0), 100) / 100
        )

    elif discount_type == "Số tiền":

        discount = min(
            subtotal,
            max(0, int(discount_value))
        )

    else:
        discount = 0

    surcharge = max(0, int(surcharge))

    before_vat = max(
        0,
        subtotal - discount + surcharge
    )

    vat = round(
        before_vat * min(max(vat_percent, 0), 100) / 100
    )

    return {
        "subtotal": subtotal,
        "discount": discount,
        "surcharge": surcharge,
        "vat": vat,
        "total": before_vat + vat
    }


# =====================================================
# 8. LƯU HÓA ĐƠN
# =====================================================

def save_order(
    cart,
    customer_name,
    customer_phone,
    staff,
    note,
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
        raise ValueError("Khách đưa chưa đủ tiền.")

    invoice_code = (
        "POS-"
        + datetime.now().strftime("%y%m%d-%H%M%S")
        + "-"
        + uuid.uuid4().hex[:4].upper()
    )

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    change = int(received) - totals["total"]

    with get_conn() as conn:

        cursor = conn.execute("""
            INSERT INTO orders(
                invoice_code,
                created_at,
                customer_name,
                customer_phone,
                staff,
                note,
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
                payment_method
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            invoice_code,
            now,
            customer_name,
            customer_phone,
            staff,
            note,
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
            payment_method
        ))

        order_id = cursor.lastrowid

        for item in cart:

            conn.execute("""
                INSERT INTO order_items(
                    order_id,
                    product_name,
                    category,
                    size,
                    size_price,
                    toppings,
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
                ", ".join(item["toppings"]) or "Không",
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


# =====================================================
# 9. TẠO HÓA ĐƠN PDF
# =====================================================

def create_pdf(order, items):

    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm
    )

    styles = getSampleStyleSheet()

    regular_font = "Helvetica"
    bold_font = "Helvetica-Bold"

    font_pairs = [
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        ),
        (
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/arialbd.ttf"
        )
    ]

    for regular_path, bold_path in font_pairs:

        if os.path.exists(regular_path):

            try:

                pdfmetrics.registerFont(
                    TTFont("POSFont", regular_path)
                )

                regular_font = "POSFont"

                if os.path.exists(bold_path):

                    pdfmetrics.registerFont(
                        TTFont("POSFontBold", bold_path)
                    )

                    bold_font = "POSFontBold"

                break

            except Exception:
                pass

    title_style = ParagraphStyle(
        "TitleVN",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=18,
        alignment=1,
        textColor=colors.HexColor("#203b35")
    )

    normal_style = ParagraphStyle(
        "NormalVN",
        parent=styles["Normal"],
        fontName=regular_font,
        fontSize=9,
        leading=13
    )

    center_style = ParagraphStyle(
        "CenterVN",
        parent=normal_style,
        alignment=1
    )

    shop_name = html.escape(
        get_setting("shop_name", "MỘC COFFEE & TEA")
    )

    shop_address = html.escape(
        get_setting("shop_address", "")
    )

    shop_phone = html.escape(
        get_setting("shop_phone", "")
    )

    story = [
        Paragraph(shop_name, title_style),
        Paragraph(shop_address or " ", center_style),
        Paragraph(
            f"Điện thoại: {shop_phone}" if shop_phone else " ",
            center_style
        ),
        Spacer(1, 8 * mm),
        Paragraph("HÓA ĐƠN THANH TOÁN", title_style),
        Spacer(1, 5 * mm),
        Paragraph(
            f"Mã hóa đơn: {html.escape(str(order['invoice_code']))}",
            normal_style
        ),
        Paragraph(
            f"Thời gian: {html.escape(str(order['created_at']))}",
            normal_style
        ),
        Paragraph(
            f"Khách hàng: {html.escape(str(order['customer_name'] or 'Khách lẻ'))}",
            normal_style
        ),
        Paragraph(
            f"Nhân viên: {html.escape(str(order['staff'] or '—'))}",
            normal_style
        ),
        Spacer(1, 5 * mm)
    ]

    rows = [
        ["Tên món", "SL", "Đơn giá", "Thành tiền"]
    ]

    for _, item in items.iterrows():

        detail = (
            f"<b>{html.escape(str(item['product_name']))}</b><br/>"
            f"Nhóm: {html.escape(str(item['category'] or ''))}<br/>"
            f"Size: {html.escape(str(item['size'] or 'Không áp dụng'))}<br/>"
            f"Topping: {html.escape(str(item['toppings'] or 'Không'))}<br/>"
            f"Ghi chú: {html.escape(str(item['note'] or '—'))}"
        )

        rows.append([
            Paragraph(detail, normal_style),
            str(item["quantity"]),
            money(item["unit_price"]),
            money(item["line_total"])
        ])

    table = Table(
        rows,
        colWidths=[95 * mm, 12 * mm, 30 * mm, 35 * mm],
        repeatRows=1
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eee9")),
        ("FONTNAME", (0, 0), (-1, -1), regular_font),
        ("FONTNAME", (0, 0), (-1, 0), bold_font),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
    ]))

    story.extend([
        table,
        Spacer(1, 5 * mm)
    ])

    summary = [
        ["Tiền hàng", money(order["subtotal"])],
        ["Giảm giá", money(order["discount_amount"])],
        ["Phụ thu", money(order["surcharge"])],
        ["VAT", money(order["vat_amount"])],
        ["TỔNG THANH TOÁN", money(order["total"])],
        ["Khách đưa", money(order["received"])],
        ["Tiền thừa", money(order["change_amount"])],
        ["Phương thức", order["payment_method"]]
    ]

    summary_table = Table(
        summary,
        colWidths=[120 * mm, 52 * mm]
    )

    summary_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), regular_font),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEABOVE", (0, 4), (-1, 4), 1, colors.HexColor("#203b35")),
        ("FONTNAME", (0, 4), (-1, 4), bold_font),
        ("FONTSIZE", (0, 4), (-1, 4), 12)
    ]))

    story.extend([
        summary_table,
        Spacer(1, 8 * mm),
        Paragraph("Cảm ơn quý khách và hẹn gặp lại!", center_style)
    ])

    doc.build(story)

    buffer.seek(0)

    return buffer.getvalue()


# =====================================================
# 10. MENU ĐIỀU HƯỚNG
# =====================================================

with st.sidebar:

    st.markdown("## ☕ MỘC POS")
    st.caption("Hệ thống quản lý bán hàng")

    page = st.radio(
        "DANH MỤC",
        [
            "Bán hàng",
            "Sản phẩm",
            "Lịch sử hóa đơn",
            "Báo cáo",
            "Cài đặt"
        ]
    )

    st.divider()
    st.caption("Mini POS · SQLite")


# =====================================================
# 11. TRANG BÁN HÀNG
# =====================================================

if page == "Bán hàng":

    st.markdown("""
    <div class="hero">
        <h1>Quản lý bán hàng</h1>
        <p>Chọn món · Tùy chỉnh · Giỏ hàng · Thanh toán</p>
    </div>
    """, unsafe_allow_html=True)

    products = get_products()
    toppings_df = get_toppings()

    menu_col, cart_col = st.columns(
        [1.1, 1],
        gap="large"
    )

    # ---------------- THỰC ĐƠN ----------------

    with menu_col:

        st.subheader("🍽️ THỰC ĐƠN")

        group = st.radio(
            "Chọn nhóm sản phẩm",
            ["Tất cả", "Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"],
            horizontal=True,
            key="menu_group"
        )

        search = st.text_input(
            "Tìm kiếm món",
            placeholder="Nhập tên sản phẩm..."
        )

        filtered = products.copy()

        if group != "Tất cả":
            filtered = filtered[
                filtered["category"] == group
            ]

        if search:
            filtered = filtered[
                filtered["name"].str.contains(
                    search,
                    case=False,
                    na=False
                )
            ]

        if filtered.empty:

            st.info("Không có sản phẩm trong nhóm này.")

        else:

            # Hiển thị các thẻ sản phẩm có ảnh.

            for start in range(0, len(filtered), 2):

                cols = st.columns(2)

                for offset, col in enumerate(cols):

                    index = start + offset

                    if index >= len(filtered):
                        continue

                    product = filtered.iloc[index]

                    with col:

                        with st.container(border=True):

                            display_product_image(
                                product["image_data"],
                                product["category"]
                            )

                            st.markdown(
                                f"**{product['name']}**"
                            )

                            st.caption(
                                f"{money(product['price'])}"
                            )

            st.divider()

            product_ids = filtered["id"].tolist()

            selected_id = st.selectbox(
                "Chọn món cần thêm",
                product_ids,
                format_func=lambda x: (
                    f"{filtered[filtered.id == x].iloc[0]['name']} "
                    f"· {money(filtered[filtered.id == x].iloc[0]['price'])}"
                ),
                key="product_choice"
            )

            selected_product = filtered[
                filtered["id"] == selected_id
            ].iloc[0]

            is_drink = (
                selected_product["category"] == "Nước uống"
            )

            st.markdown(
                f"#### {'🥤' if is_drink else '🍰'} "
                f"{selected_product['name']}"
            )

            display_product_image(
                selected_product["image_data"],
                selected_product["category"]
            )

            with st.form("add_item_form"):

                quantity = st.number_input(
                    "Số lượng",
                    min_value=1,
                    max_value=99,
                    value=1,
                    step=1
                )

                if is_drink:

                    c1, c2 = st.columns(2)

                    size = c1.selectbox(
                        "Kích cỡ",
                        list(DRINK_SIZES.keys())
                    )

                    sugar = c2.selectbox(
                        "Đường",
                        ["0%", "25%", "50%", "75%", "100%"],
                        index=2
                    )

                    ice = st.selectbox(
                        "Lượng đá",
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

                    topping_options = {}

                    for _, topping in toppings_df.iterrows():

                        topping_options[
                            f"{topping['name']} (+{money(topping['price'])})"
                        ] = (
                            topping["name"],
                            int(topping["price"])
                        )

                    selected_toppings = st.multiselect(
                        "Topping",
                        list(topping_options.keys())
                    )

                else:

                    size = "Không áp dụng"
                    sugar = "Không áp dụng"
                    ice = "Không áp dụng"
                    temperature = "Không áp dụng"
                    selected_toppings = []
                    topping_options = {}

                    st.info(
                        "Đây là sản phẩm đồ ăn. "
                        "Không cần chọn size, đường, đá hoặc topping."
                    )

                item_note = st.text_input(
                    "Ghi chú món",
                    placeholder="Ví dụ: làm nóng bánh, đóng gói riêng..."
                )

                add_button = st.form_submit_button(
                    "＋ THÊM VÀO GIỎ HÀNG",
                    type="primary",
                    use_container_width=True
                )

                if add_button:

                    topping_list = [
                        topping_options[x]
                        for x in selected_toppings
                    ]

                    topping_names = [
                        x[0] for x in topping_list
                    ]

                    topping_price = sum(
                        x[1] for x in topping_list
                    )

                    size_price = (
                        DRINK_SIZES[size] if is_drink else 0
                    )

                    unit_price = (
                        int(selected_product["price"])
                        + size_price
                        + topping_price
                    )

                    qty = int(quantity)

                    new_item = {
                        "key": uuid.uuid4().hex,
                        "product_id": int(selected_product["id"]),
                        "name": selected_product["name"],
                        "category": selected_product["category"],
                        "image_data": selected_product["image_data"],
                        "size": size,
                        "size_price": size_price,
                        "toppings": topping_names,
                        "toppings_price": topping_price,
                        "sugar": sugar,
                        "ice": ice,
                        "temperature": temperature,
                        "quantity": qty,
                        "unit_price": unit_price,
                        "line_total": unit_price * qty,
                        "note": item_note.strip()
                    }

                    st.session_state.cart.append(new_item)

                    st.success(
                        f"Đã thêm {new_item['name']} vào giỏ hàng."
                    )

                    st.rerun()

    # ---------------- GIỎ HÀNG ----------------

    with cart_col:

        st.subheader("🛒 GIỎ HÀNG")

        if not st.session_state.cart:

            st.info("Chưa có sản phẩm nào.")

        else:

            for index, item in enumerate(
                st.session_state.cart
            ):

                with st.container(border=True):

                    c1, c2 = st.columns([1, 3])

                    with c1:
                        display_product_image(
                            item.get("image_data"),
                            item["category"]
                        )

                    with c2:

                        st.markdown(
                            f"**{index + 1}. {item['name']}**"
                        )

                        st.markdown(
                            f"Giá: {money(item['unit_price'])}"
                        )

                        if st.button(
                            "🗑️ Xóa món",
                            key=f"remove_{item['key']}"
                        ):

                            st.session_state.cart.pop(index)
                            st.rerun()

                    if item["category"] == "Nước uống":

                        st.caption(
                            f"Size {item['size']} · "
                            f"Đường {item['sugar']} · "
                            f"{item['ice']} · "
                            f"{item['temperature']}"
                        )

                        st.caption(
                            "Topping: "
                            + (", ".join(item["toppings"]) or "Không")
                        )

                    if item["note"]:
                        st.caption(
                            f"Ghi chú: {item['note']}"
                        )

                    qcol, pcol = st.columns([1, 2])

                    new_qty = qcol.number_input(
                        "Số lượng",
                        min_value=1,
                        max_value=99,
                        value=int(item["quantity"]),
                        key=f"qty_{item['key']}"
                    )

                    item["quantity"] = int(new_qty)

                    item["line_total"] = (
                        item["unit_price"] * item["quantity"]
                    )

                    pcol.markdown(
                        f"**Thành tiền: {money(item['line_total'])}**"
                    )

            if st.button(
                "Xóa toàn bộ giỏ hàng",
                use_container_width=True
            ):

                st.session_state.cart = []
                st.rerun()

        # ---------------- THANH TOÁN ----------------

        subtotal = sum(
            item["line_total"]
            for item in st.session_state.cart
        )

        st.divider()
        st.subheader("💳 THANH TOÁN")

        discount_type = st.selectbox(
            "Giảm giá",
            ["Không giảm", "Phần trăm", "Số tiền"]
        )

        discount_value = 0.0

        if discount_type == "Phần trăm":

            discount_value = st.number_input(
                "Mức giảm (%)",
                min_value=0.0,
                max_value=100.0,
                value=0.0
            )

        elif discount_type == "Số tiền":

            discount_value = st.number_input(
                "Mức giảm (VND)",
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

        vat_percent = 0.0

        if vat_enabled:

            vat_percent = st.number_input(
                "VAT (%)",
                min_value=0.0,
                max_value=100.0,
                value=8.0
            )

        totals = calculate_total(
            subtotal,
            discount_type,
            discount_value,
            surcharge,
            vat_percent
        )

        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">TỔNG THANH TOÁN</div>
            <div class="metric-value">{money(totals['total'])}</div>
            <div class="metric-label">
                Tiền hàng: {money(totals['subtotal'])}<br>
                Giảm giá: {money(totals['discount'])}<br>
                Phụ thu: {money(totals['surcharge'])}<br>
                VAT: {money(totals['vat'])}
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.write("")

        customer_name = st.text_input("Tên khách hàng")
        customer_phone = st.text_input("Số điện thoại")

        staff = st.text_input(
            "Nhân viên",
            value="Thu ngân"
        )

        order_note = st.text_area("Ghi chú đơn hàng")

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

        change = max(
            0,
            int(received) - totals["total"]
        )

        st.caption(
            f"Tiền thừa: **{money(change)}**"
        )

        if st.button(
            "✓ XÁC NHẬN THANH TOÁN",
            type="primary",
            use_container_width=True
        ):

            if not st.session_state.cart:

                st.error(
                    "Giỏ hàng đang trống. Hãy thêm món trước."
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
                        vat_percent,
                        int(received),
                        payment_method
                    )

                    st.session_state.last_order_id = order_id
                    st.session_state.cart = []

                    st.success("Thanh toán thành công!")
                    st.rerun()

                except Exception as e:

                    st.error(
                        f"Không thể lưu hóa đơn: {e}"
                    )

    # ---------------- HÓA ĐƠN VỪA TẠO ----------------

    if st.session_state.last_order_id:

        order = get_order(
            st.session_state.last_order_id
        )

        if order:

            st.divider()
            st.subheader("✅ HÓA ĐƠN VỪA TẠO")

            st.success(
                f"{order['invoice_code']} · "
                f"Tổng tiền: {money(order['total'])}"
            )

            items = get_order_items(order["id"])

            pdf_data = create_pdf(order, items)

            st.download_button(
                "⬇ TẢI HÓA ĐƠN PDF",
                data=pdf_data,
                file_name=f"{order['invoice_code']}.pdf",
                mime="application/pdf"
            )

            with st.expander("Xem chi tiết hóa đơn"):

                st.dataframe(
                    items,
                    use_container_width=True,
                    hide_index=True
                )


# =====================================================
# 12. QUẢN LÝ SẢN PHẨM
# =====================================================

elif page == "Sản phẩm":

    st.markdown("""
    <div class="hero">
        <h1>Quản lý sản phẩm</h1>
        <p>Thêm, sửa, xóa và quản lý hình ảnh sản phẩm</p>
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2 = st.tabs([
        "Sản phẩm",
        "Topping"
    ])

    # ---------------- SẢN PHẨM ----------------

    with tab1:

        all_products = get_products(active_only=False)

        if all_products.empty:
            st.info("Chưa có sản phẩm.")

        else:

            st.dataframe(
                all_products[
                    ["id", "name", "category", "price", "active"]
                ].rename(columns={
                    "id": "ID",
                    "name": "Tên sản phẩm",
                    "category": "Nhóm",
                    "price": "Giá",
                    "active": "Đang bán"
                }),
                use_container_width=True,
                hide_index=True
            )

        with st.expander("＋ THÊM SẢN PHẨM"):

            with st.form("new_product"):

                name = st.text_input("Tên sản phẩm")

                category = st.selectbox(
                    "Nhóm sản phẩm",
                    CATEGORIES
                )

                price = st.number_input(
                    "Giá bán (VND)",
                    min_value=0,
                    value=30000,
                    step=1000
                )

                image_file = st.file_uploader(
                    "Ảnh sản phẩm",
                    type=["jpg", "jpeg", "png", "webp"],
                    key="new_product_image"
                )

                add = st.form_submit_button(
                    "Thêm sản phẩm",
                    type="primary"
                )

                if add:

                    if not name.strip():

                        st.error("Vui lòng nhập tên sản phẩm.")

                    else:

                        try:

                            image_data = save_uploaded_image(image_file)

                            with get_conn() as conn:

                                conn.execute("""
                                    INSERT INTO products(
                                        name,
                                        category,
                                        price,
                                        image_data
                                    )
                                    VALUES (?, ?, ?, ?)
                                """, (
                                    name.strip(),
                                    category,
                                    int(price),
                                    image_data
                                ))

                            st.success("Đã thêm sản phẩm.")
                            st.rerun()

                        except Exception as e:

                            st.error(str(e))

        # ---------------- SỬA SẢN PHẨM ----------------

        with st.expander("SỬA SẢN PHẨM"):

            if not all_products.empty:

                pid = st.selectbox(
                    "Chọn sản phẩm",
                    all_products["id"].tolist(),
                    format_func=lambda x: (
                        all_products[
                            all_products.id == x
                        ].iloc[0]["name"]
                    )
                )

                product = all_products[
                    all_products.id == pid
                ].iloc[0]

                display_product_image(
                    product["image_data"],
                    product["category"]
                )

                with st.form("edit_product"):

                    new_name = st.text_input(
                        "Tên",
                        value=product["name"]
                    )

                    new_category = st.selectbox(
                        "Nhóm",
                        CATEGORIES,
                        index=(
                            CATEGORIES.index(product["category"])
                            if product["category"] in CATEGORIES
                            else 0
                        )
                    )

                    new_price = st.number_input(
                        "Giá",
                        min_value=0,
                        value=int(product["price"]),
                        step=1000
                    )

                    active = st.checkbox(
                        "Đang kinh doanh",
                        value=bool(product["active"])
                    )

                    new_image = st.file_uploader(
                        "Thay ảnh sản phẩm (để trống nếu giữ ảnh cũ)",
                        type=["jpg", "jpeg", "png", "webp"],
                        key=f"edit_image_{pid}"
                    )

                    save = st.form_submit_button(
                        "Lưu thay đổi"
                    )

                    if save:

                        if not new_name.strip():

                            st.error("Tên không được để trống.")

                        else:

                            try:

                                image_data = save_uploaded_image(new_image)

                                with get_conn() as conn:

                                    if image_data is not None:

                                        conn.execute("""
                                            UPDATE products
                                            SET name=?, category=?, price=?,
                                                active=?, image_data=?
                                            WHERE id=?
                                        """, (
                                            new_name.strip(),
                                            new_category,
                                            int(new_price),
                                            int(active),
                                            image_data,
                                            int(pid)
                                        ))

                                    else:

                                        conn.execute("""
                                            UPDATE products
                                            SET name=?, category=?, price=?, active=?
                                            WHERE id=?
                                        """, (
                                            new_name.strip(),
                                            new_category,
                                            int(new_price),
                                            int(active),
                                            int(pid)
                                        ))

                                st.success("Đã cập nhật sản phẩm.")
                                st.rerun()

                            except Exception as e:

                                st.error(str(e))

                if st.button(
                    "Xóa sản phẩm",
                    key="delete_product"
                ):

                    with get_conn() as conn:

                        conn.execute(
                            "DELETE FROM products WHERE id=?",
                            (int(pid),)
                        )

                    st.success("Đã xóa sản phẩm.")
                    st.rerun()

    # ---------------- TOPPING ----------------

    with tab2:

        all_toppings = get_toppings(active_only=False)

        st.dataframe(
            all_toppings,
            use_container_width=True,
            hide_index=True
        )

        with st.expander("＋ THÊM TOPPING"):

            with st.form("new_topping"):

                topping_name = st.text_input("Tên topping")

                topping_price = st.number_input(
                    "Giá topping",
                    min_value=0,
                    value=7000,
                    step=1000
                )

                add_topping = st.form_submit_button(
                    "Thêm topping"
                )

                if add_topping:

                    if not topping_name.strip():

                        st.error("Hãy nhập tên topping.")

                    else:

                        try:

                            with get_conn() as conn:

                                conn.execute("""
                                    INSERT INTO toppings(name, price)
                                    VALUES (?, ?)
                                """, (
                                    topping_name.strip(),
                                    int(topping_price)
                                ))

                            st.success("Đã thêm topping.")
                            st.rerun()

                        except sqlite3.IntegrityError:

                            st.error("Topping đã tồn tại.")

        with st.expander("SỬA TOPPING"):

            if not all_toppings.empty:

                tid = st.selectbox(
                    "Chọn topping",
                    all_toppings["id"].tolist(),
                    format_func=lambda x: (
                        all_toppings[
                            all_toppings.id == x
                        ].iloc[0]["name"]
                    )
                )

                topping = all_toppings[
                    all_toppings.id == tid
                ].iloc[0]

                with st.form("edit_topping"):

                    new_name = st.text_input(
                        "Tên",
                        value=topping["name"]
                    )

                    new_price = st.number_input(
                        "Giá",
                        min_value=0,
                        value=int(topping["price"]),
                        step=1000
                    )

                    active = st.checkbox(
                        "Đang bán",
                        value=bool(topping["active"])
                    )

                    save = st.form_submit_button(
                        "Lưu topping"
                    )

                    if save:

                        try:

                            with get_conn() as conn:

                                conn.execute("""
                                    UPDATE toppings
                                    SET name=?, price=?, active=?
                                    WHERE id=?
                                """, (
                                    new_name.strip(),
                                    int(new_price),
                                    int(active),
                                    int(tid)
                                ))

                            st.success("Đã cập nhật topping.")
                            st.rerun()

                        except sqlite3.IntegrityError:

                            st.error("Tên topping đã tồn tại.")

                if st.button(
                    "Xóa topping",
                    key="delete_topping"
                ):

                    with get_conn() as conn:

                        conn.execute(
                            "DELETE FROM toppings WHERE id=?",
                            (int(tid),)
                        )

                    st.success("Đã xóa topping.")
                    st.rerun()


# =====================================================
# 13. LỊCH SỬ HÓA ĐƠN
# =====================================================

elif page == "Lịch sử hóa đơn":

    st.markdown("""
    <div class="hero">
        <h1>Lịch sử hóa đơn</h1>
        <p>Tra cứu các giao dịch đã thanh toán</p>
    </div>
    """, unsafe_allow_html=True)

    c1, c2 = st.columns(2)

    start_date = c1.date_input(
        "Từ ngày",
        value=date.today() - timedelta(days=30)
    )

    end_date = c2.date_input(
        "Đến ngày",
        value=date.today()
    )

    keyword = st.text_input("Tìm mã hóa đơn")

    if start_date > end_date:

        st.error("Ngày bắt đầu không được lớn hơn ngày kết thúc.")

    else:

        with get_conn() as conn:

            orders = pd.read_sql_query("""
                SELECT *
                FROM orders
                WHERE date(created_at) BETWEEN ? AND ?
                ORDER BY id DESC
            """, conn, params=(
                start_date.isoformat(),
                end_date.isoformat()
            ))

        if keyword:

            orders = orders[
                orders["invoice_code"].str.contains(
                    keyword,
                    case=False,
                    na=False
                )
            ]

        if orders.empty:

            st.info("Không tìm thấy hóa đơn.")

        else:

            st.dataframe(
                orders[
                    [
                        "invoice_code",
                        "created_at",
                        "customer_name",
                        "total",
                        "payment_method"
                    ]
                ].rename(columns={
                    "invoice_code": "Mã hóa đơn",
                    "created_at": "Thời gian",
                    "customer_name": "Khách hàng",
                    "total": "Tổng tiền",
                    "payment_method": "Thanh toán"
                }),
                use_container_width=True,
                hide_index=True
            )

            code = st.selectbox(
                "Chọn hóa đơn",
                orders["invoice_code"].tolist()
            )

            order_row = orders[
                orders["invoice_code"] == code
            ].iloc[0]

            order = dict(order_row)

            items = get_order_items(order["id"])

            st.subheader("Chi tiết hóa đơn")

            st.write("Mã:", order["invoice_code"])
            st.write(
                "Khách hàng:",
                order["customer_name"] or "Khách lẻ"
            )
            st.write(
                "Tổng thanh toán:",
                money(order["total"])
            )

            st.dataframe(
                items,
                use_container_width=True,
                hide_index=True
            )

            pdf = create_pdf(order, items)

            st.download_button(
                "Tải hóa đơn PDF",
                data=pdf,
                file_name=f"{code}.pdf",
                mime="application/pdf"
            )


# =====================================================
# 14. BÁO CÁO DOANH THU
# =====================================================

elif page == "Báo cáo":

    st.markdown("""
    <div class="hero">
        <h1>Báo cáo doanh thu</h1>
        <p>Theo dõi doanh thu và giao dịch</p>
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

        report = pd.read_sql_query("""
            SELECT *
            FROM orders
            WHERE date(created_at) >= ?
            ORDER BY created_at
        """, conn, params=(start.isoformat(),))

    if report.empty:

        st.info("Chưa có dữ liệu doanh thu.")

    else:

        revenue = int(report["total"].sum())
        count = len(report)
        average = int(revenue / count) if count else 0

        c1, c2, c3 = st.columns(3)

        c1.metric("Doanh thu", money(revenue))
        c2.metric("Số hóa đơn", count)
        c3.metric("Trung bình / hóa đơn", money(average))

        report["Ngày"] = pd.to_datetime(
            report["created_at"]
        ).dt.date.astype(str)

        daily = report.groupby(
            "Ngày",
            as_index=False
        )["total"].sum()

        daily.columns = ["Ngày", "Doanh thu"]

        st.subheader("Doanh thu theo ngày")

        st.bar_chart(
            daily.set_index("Ngày")
        )

        st.subheader("Phương thức thanh toán")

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

        st.subheader("Danh sách hóa đơn")

        st.dataframe(
            report[
                [
                    "invoice_code",
                    "created_at",
                    "total",
                    "payment_method"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )


# =====================================================
# 15. CÀI ĐẶT CỬA HÀNG
# =====================================================

elif page == "Cài đặt":

    st.markdown("""
    <div class="hero">
        <h1>Cài đặt cửa hàng</h1>
        <p>Thông tin được hiển thị trên hóa đơn</p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("shop_settings"):

        shop_name = st.text_input(
            "Tên quán",
            value=get_setting(
                "shop_name",
                "MỘC COFFEE & TEA"
            )
        )

        shop_address = st.text_input(
            "Địa chỉ",
            value=get_setting("shop_address", "")
        )

        shop_phone = st.text_input(
            "Số điện thoại",
            value=get_setting("shop_phone", "")
        )

        save = st.form_submit_button(
            "Lưu thông tin",
            type="primary"
        )

        if save:

            save_setting(
                "shop_name",
                shop_name.strip()
            )

            save_setting(
                "shop_address",
                shop_address.strip()
            )

            save_setting(
                "shop_phone",
                shop_phone.strip()
            )

            st.success("Đã lưu thông tin cửa hàng.")

    st.info(
        "Thông tin cửa hàng được lưu trong database SQLite."
    )


# =====================================================
# 16. CHÂN TRANG
# =====================================================

st.sidebar.divider()
st.sidebar.caption("Mộc POS · Mini Point of Sale")
