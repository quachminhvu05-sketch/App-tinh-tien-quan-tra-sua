
# -*- coding: utf-8 -*-
import os
import uuid
import html
from datetime import datetime, date, timedelta
from io import BytesIO

import pandas as pd
import streamlit as st
from supabase import create_client, Client
from google import genai

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)

# =========================================================
# 1. CẤU HÌNH CHUNG
# =========================================================

st.set_page_config(
    page_title="Mộc POS | Coffee & Tea",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

GEMINI_MODEL = "gemini-3.5-flash-lite"

CATEGORIES = ["Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"]
DRINK_SIZES = {"S": 0, "M": 5000, "L": 10000}
PAYMENT_METHODS = ["Tiền mặt", "Chuyển khoản", "Thẻ", "Khác"]

PRODUCT_IMAGE_URLS = {
    "Trà sữa truyền thống": "https://images.unsplash.com/photo-1676693420436-7fa448f054eb?auto=format&fit=crop&w=900&q=85",
    "Trà sữa matcha": "https://images.unsplash.com/photo-1748404787937-17349e42ed30?auto=format&fit=crop&w=900&q=85",
    "Trà đào cam sả": "https://images.unsplash.com/photo-1676693420436-7fa448f054eb?auto=format&fit=crop&w=900&q=85",
    "Trà vải": "https://images.unsplash.com/photo-1758705206938-a196ac3ae3bb?auto=format&fit=crop&w=900&q=85",
    "Bạc xỉu": "https://images.unsplash.com/photo-1779370052520-44f2acbf013f?auto=format&fit=crop&w=900&q=85",
    "Cà phê sữa": "https://images.unsplash.com/photo-1658238124280-5b0eb91ebd01?auto=format&fit=crop&w=900&q=85",
    "Matcha đá xay": "https://images.unsplash.com/photo-1748404787937-17349e42ed30?auto=format&fit=crop&w=900&q=85",
    "Chocolate đá xay": "https://images.unsplash.com/photo-1713274786002-fc911a7939e5?auto=format&fit=crop&w=900&q=85",
    "Bánh tiramisu": "https://images.unsplash.com/photo-1740782440952-cecf53abe574?auto=format&fit=crop&w=900&q=85",
    "Croissant bơ": "https://images.unsplash.com/photo-1736173985692-81a8180dac20?auto=format&fit=crop&w=900&q=85",
    "Cheesecake": "https://images.unsplash.com/photo-1713274786002-fc911a7939e5?auto=format&fit=crop&w=900&q=85",
    "Bánh mousse chocolate": "https://images.unsplash.com/photo-1713274786002-fc911a7939e5?auto=format&fit=crop&w=900&q=85",
    "Khoai tây chiên": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85",
    "Sandwich gà": "https://images.unsplash.com/photo-1658238124280-5b0eb91ebd01?auto=format&fit=crop&w=900&q=85",
    "Gà viên chiên": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85",
    "Xúc xích chiên": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85"
}

CATEGORY_IMAGE_URLS = {
    "Nước uống": "https://images.unsplash.com/photo-1758705206938-a196ac3ae3bb?auto=format&fit=crop&w=900&q=85",
    "Bánh": "https://images.unsplash.com/photo-1740782440952-cecf53abe574?auto=format&fit=crop&w=900&q=85",
    "Đồ ăn nhẹ": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85",
    "Khác": "https://images.unsplash.com/photo-1658238124280-5b0eb91ebd01?auto=format&fit=crop&w=900&q=85"
}

SAMPLE_PRODUCTS = [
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

SAMPLE_TOPPINGS = [
    ("Trân châu đen", 7000),
    ("Trân châu trắng", 7000),
    ("Thạch trái cây", 6000),
    ("Pudding trứng", 8000),
    ("Kem cheese", 10000),
    ("Shot espresso", 10000)
]

# =========================================================
# 2. CSS - GIAO DIỆN MỘC HIỆN ĐẠI
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');

:root {
    --moc-green: #315b4d;
    --moc-dark: #203b35;
    --moc-light: #e8eee9;
    --moc-cream: #f7f7f2;
    --moc-brown: #8b674c;
    --moc-text: #26352f;
}

html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif;
}

.stApp {
    background: var(--moc-cream);
    color: var(--moc-text);
}

header[data-testid="stHeader"] {
    background: transparent;
}

section[data-testid="stSidebar"] {
    background: var(--moc-dark);
}

section[data-testid="stSidebar"] * {
    color: #ffffff !important;
}

section[data-testid="stSidebar"] div[data-testid="stRadio"] label {
    padding: 7px 5px;
}

.hero {
    background: linear-gradient(120deg, #203b35 0%, #426c5b 100%);
    color: white;
    padding: 28px;
    border-radius: 18px;
    margin-bottom: 22px;
    box-shadow: 0 5px 18px rgba(32,59,53,.12);
}

.hero h1 {
    color: white;
    font-size: 29px;
    font-weight: 800;
    margin: 0;
}

.hero p {
    color: #e4eee7;
    margin: 7px 0 0 0;
    font-size: 14px;
}

.section-heading {
    color: #203b35;
    font-weight: 800;
    font-size: 19px;
    margin: 10px 0 15px 0;
}

.metric-card {
    background: white;
    border: 1px solid #e6e9e2;
    border-radius: 16px;
    padding: 18px;
    box-shadow: 0 3px 12px rgba(0,0,0,.025);
}

.metric-label {
    color: #748078;
    font-size: 12px;
    font-weight: 600;
}

.metric-value {
    color: #203b35;
    font-size: 24px;
    font-weight: 800;
    margin-top: 5px;
}

.product-card {
    background: white;
    border: 1px solid #e6e9e2;
    border-radius: 15px;
    padding: 10px;
    margin-bottom: 12px;
}

.product-name {
    font-weight: 700;
    color: #203b35;
    font-size: 14px;
}

.product-price {
    color: #8b674c;
    font-weight: 800;
    font-size: 15px;
}

div[data-testid="stButton"] button,
div[data-testid="stFormSubmitButton"] button {
    border-radius: 10px;
    font-weight: 600;
    min-height: 40px;
}

div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: #315b4d;
    border-color: #315b4d;
    color: white;
}

div[data-testid="stButton"] button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
    background: #203b35;
    border-color: #203b35;
}

div[data-testid="stTextInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stTextArea"] textarea {
    border-radius: 10px;
}

div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {
    border-radius: 10px;
}

div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #e6e9e2;
    padding: 14px;
    border-radius: 13px;
}

div[data-testid="stDataFrame"] {
    border-radius: 12px;
}

hr {
    border-color: #e2e7df;
}

.footer-moc {
    text-align: center;
    color: #87928a;
    font-size: 12px;
    padding: 18px 0 5px 0;
}
</style>
""", unsafe_allow_html=True)

# =========================================================
# 3. TIỆN ÍCH
# =========================================================

def money(value):
    try:
        return f"{int(float(value or 0)):,}".replace(",", ".") + " đ"
    except (ValueError, TypeError):
        return "0 đ"


def get_secret(name):
    try:
        value = st.secrets.get(name, "")
        if value:
            return value
    except Exception:
        pass
    return os.getenv(name, "")


def safe_image(product):
    image = product.get("image_url")
    if isinstance(image, str) and image.strip():
        return image.strip()
    name = product.get("name", "")
    category = product.get("category", "Khác")
    return PRODUCT_IMAGE_URLS.get(
        name,
        CATEGORY_IMAGE_URLS.get(category, CATEGORY_IMAGE_URLS["Khác"])
    )


def active_value(value):
    return value is True or str(value).lower() in ("1", "true", "yes")


def empty_to_none(value):
    value = str(value or "").strip()
    return value if value else None


def show_hero(title, subtitle):
    st.markdown(
        f'<div class="hero"><h1>{html.escape(title)}</h1>'
        f'<p>{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True
    )


def show_metric(label, value, description=""):
    st.markdown(
        f'<div class="metric-card">'
        f'<div class="metric-label">{html.escape(str(label))}</div>'
        f'<div class="metric-value">{html.escape(str(value))}</div>'
        f'<div class="metric-label">{html.escape(str(description))}</div>'
        f'</div>',
        unsafe_allow_html=True
    )


def safe_dataframe(data, columns=None):
    if data is None or data.empty:
        st.info("Chưa có dữ liệu.")
        return
    if columns:
        available = [c for c in columns if c in data.columns]
        data = data[available]
    st.dataframe(data, use_container_width=True, hide_index=True)


# =========================================================
# 4. KẾT NỐI SUPABASE
# =========================================================

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error(
        "Chưa cấu hình SUPABASE_URL hoặc SUPABASE_KEY. "
        "Vui lòng thêm hai giá trị này trong Streamlit Secrets."
    )
    st.stop()

try:
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    supabase.table("products").select("id").limit(1).execute()
except Exception as e:
    st.error(f"Không thể kết nối Supabase: {e}")
    st.stop()


# =========================================================
# 5. HÀM TRUY VẤN DỮ LIỆU
# =========================================================

@st.cache_data(ttl=30, show_spinner=False)
def load_products():
    result = (
        supabase.table("products")
        .select("*")
        .order("name")
        .execute()
    )
    return pd.DataFrame(result.data or [])


@st.cache_data(ttl=30, show_spinner=False)
def load_toppings():
    result = (
        supabase.table("toppings")
        .select("*")
        .order("name")
        .execute()
    )
    return pd.DataFrame(result.data or [])


def get_products(active_only=True):
    data = load_products()
    if data.empty:
        return data
    if active_only and "active" in data.columns:
        data = data[data["active"].apply(active_value)]
    return data.copy()


def get_toppings(active_only=True):
    data = load_toppings()
    if data.empty:
        return data
    if active_only and "active" in data.columns:
        data = data[data["active"].apply(active_value)]
    return data.copy()


def refresh_catalog():
    load_products.clear()
    load_toppings.clear()


def get_setting(key, default=""):
    result = (
        supabase.table("settings")
        .select("setting_value")
        .eq("setting_key", key)
        .limit(1)
        .execute()
    )
    if result.data:
        return result.data[0].get("setting_value", default)
    return default


def save_setting(key, value):
    supabase.table("settings").upsert(
        {
            "setting_key": key,
            "setting_value": str(value)
        },
        on_conflict="setting_key"
    ).execute()


def get_order(order_id):
    result = (
        supabase.table("orders")
        .select("*")
        .eq("id", order_id)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def get_order_items(order_id):
    result = (
        supabase.table("order_items")
        .select("*")
        .eq("order_id", order_id)
        .execute()
    )
    return pd.DataFrame(result.data or [])


def get_all_orders():
    result = (
        supabase.table("orders")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )
    return pd.DataFrame(result.data or [])


# =========================================================
# 6. KHỞI TẠO DỮ LIỆU
# =========================================================

def init_data():
    products = (
        supabase.table("products")
        .select("id")
        .limit(1)
        .execute()
    )

    if not products.data:
        rows = []
        for name, category, price in SAMPLE_PRODUCTS:
            rows.append({
                "name": name,
                "category": category,
                "price": price,
                "active": 1,
                "image_url": PRODUCT_IMAGE_URLS.get(
                    name,
                    CATEGORY_IMAGE_URLS.get(category, "")
                )
            })
        supabase.table("products").insert(rows).execute()

    toppings = (
        supabase.table("toppings")
        .select("id")
        .limit(1)
        .execute()
    )

    if not toppings.data:
        rows = [
            {"name": name, "price": price, "active": 1}
            for name, price in SAMPLE_TOPPINGS
        ]
        supabase.table("toppings").insert(rows).execute()

    defaults = {
        "shop_name": "MỘC COFFEE & TEA",
        "shop_address": "",
        "shop_phone": ""
    }

    for key, value in defaults.items():
        existing = (
            supabase.table("settings")
            .select("setting_key")
            .eq("setting_key", key)
            .limit(1)
            .execute()
        )
        if not existing.data:
            save_setting(key, value)


try:
    init_data()
except Exception as e:
    st.error(f"Lỗi khởi tạo dữ liệu Supabase: {e}")
    st.stop()


# =========================================================
# 7. SESSION STATE
# =========================================================

DEFAULT_STATE = {
    "cart": [],
    "last_order_id": None,
    "gemini_chat_history": [],
    "customer_cart": [],
    "customer_last_order": None
}

for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# 8. TÍNH TIỀN
# =========================================================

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
            subtotal * min(max(float(discount_value), 0), 100) / 100
        )
    elif discount_type == "Số tiền":
        discount = min(
            subtotal,
            max(0, int(discount_value))
        )
    else:
        discount = 0

    surcharge = max(0, int(surcharge))
    before_vat = max(0, subtotal - discount + surcharge)
    vat_percent = min(max(float(vat_percent), 0), 100)
    vat = round(before_vat * vat_percent / 100)

    return {
        "subtotal": subtotal,
        "discount": discount,
        "surcharge": surcharge,
        "vat": vat,
        "total": before_vat + vat
    }


# =========================================================
# 9. LƯU ĐƠN HÀNG
# =========================================================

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

    if int(received) < int(totals["total"]):
        raise ValueError("Số tiền khách đưa chưa đủ.")

    invoice_code = (
        "MOC-" + datetime.now().strftime("%y%m%d-%H%M%S")
        + "-" + uuid.uuid4().hex[:4].upper()
    )

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    change = int(received) - int(totals["total"])

    order_data = {
        "invoice_code": invoice_code,
        "created_at": now,
        "customer_name": empty_to_none(customer_name),
        "customer_phone": empty_to_none(customer_phone),
        "staff": empty_to_none(staff),
        "note": empty_to_none(note),
        "subtotal": int(totals["subtotal"]),
        "discount_type": discount_type,
        "discount_value": float(discount_value),
        "discount_amount": int(totals["discount"]),
        "surcharge": int(totals["surcharge"]),
        "vat_percent": float(vat_percent),
        "vat_amount": int(totals["vat"]),
        "total": int(totals["total"]),
        "received": int(received),
        "change_amount": change,
        "payment_method": payment_method
    }

    result = (
        supabase.table("orders")
        .insert(order_data)
        .execute()
    )

    if not result.data:
        raise RuntimeError("Không nhận được dữ liệu hóa đơn từ Supabase.")

    order_id = result.data[0]["id"]

    item_rows = []

    for item in cart:
        item_rows.append({
            "order_id": order_id,
            "product_name": item["name"],
            "category": item["category"],
            "size": item["size"],
            "size_price": int(item["size_price"]),
            "toppings": ", ".join(item["toppings"]) or "Không",
            "toppings_price": int(item["toppings_price"]),
            "sugar": item["sugar"],
            "ice": item["ice"],
            "temperature": item["temperature"],
            "quantity": int(item["quantity"]),
            "unit_price": int(item["unit_price"]),
            "line_total": int(item["line_total"]),
            "note": item["note"]
        })

    if item_rows:
        supabase.table("order_items").insert(item_rows).execute()

    return order_id


# =========================================================
# 10. XUẤT HÓA ĐƠN PDF
# =========================================================

def create_pdf(order, items):
    buffer = BytesIO()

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
                    TTFont("MocFont", regular_path)
                )
                regular_font = "MocFont"

                if os.path.exists(bold_path):
                    pdfmetrics.registerFont(
                        TTFont("MocFontBold", bold_path)
                    )
                    bold_font = "MocFontBold"
                break
            except Exception:
                continue

    title_style = ParagraphStyle(
        "MocTitle",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=18,
        alignment=1,
        textColor=colors.HexColor("#203b35"),
        leading=23
    )

    normal_style = ParagraphStyle(
        "MocNormal",
        parent=styles["Normal"],
        fontName=regular_font,
        fontSize=9,
        leading=13
    )

    center_style = ParagraphStyle(
        "MocCenter",
        parent=normal_style,
        alignment=1
    )

    shop_name = html.escape(
        str(get_setting("shop_name", "MỘC COFFEE & TEA"))
    )
    shop_address = html.escape(
        str(get_setting("shop_address", ""))
    )
    shop_phone = html.escape(
        str(get_setting("shop_phone", ""))
    )

    story = [
        Paragraph(shop_name, title_style),
        Paragraph(shop_address or " ", center_style),
        Paragraph(
            f"Điện thoại: {shop_phone}" if shop_phone else " ",
            center_style
        ),
        Spacer(1, 7 * mm),
        Paragraph("HÓA ĐƠN THANH TOÁN", title_style),
        Spacer(1, 5 * mm),
        Paragraph(
            f"Mã hóa đơn: {html.escape(str(order.get('invoice_code', '')))}",
            normal_style
        ),
        Paragraph(
            f"Thời gian: {html.escape(str(order.get('created_at', '')))}",
            normal_style
        ),
        Paragraph(
            f"Khách hàng: {html.escape(str(order.get('customer_name') or 'Khách lẻ'))}",
            normal_style
        ),
        Paragraph(
            f"Nhân viên: {html.escape(str(order.get('staff') or '—'))}",
            normal_style
        ),
        Spacer(1, 5 * mm)
    ]

    rows = [["Tên món", "SL", "Đơn giá", "Thành tiền"]]

    if not items.empty:
        for _, item in items.iterrows():
            detail = (
                f"<b>{html.escape(str(item.get('product_name', '')))}</b><br/>"
                f"Nhóm: {html.escape(str(item.get('category') or ''))}<br/>"
                f"Size: {html.escape(str(item.get('size') or 'Không áp dụng'))}<br/>"
                f"Topping: {html.escape(str(item.get('toppings') or 'Không'))}<br/>"
                f"Ghi chú: {html.escape(str(item.get('note') or '—'))}"
            )

            rows.append([
                Paragraph(detail, normal_style),
                str(item.get("quantity", 0)),
                money(item.get("unit_price", 0)),
                money(item.get("line_total", 0))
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
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5cc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
    ]))

    story.extend([table, Spacer(1, 5 * mm)])

    summary = [
        ["Tiền hàng", money(order.get("subtotal", 0))],
        ["Giảm giá", money(order.get("discount_amount", 0))],
        ["Phụ thu", money(order.get("surcharge", 0))],
        ["VAT", money(order.get("vat_amount", 0))],
        ["TỔNG THANH TOÁN", money(order.get("total", 0))],
        ["Khách đưa", money(order.get("received", 0))],
        ["Tiền thừa", money(order.get("change_amount", 0))],
        ["Phương thức", str(order.get("payment_method", ""))]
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


# =========================================================
# 11. THÀNH PHẦN GIỎ HÀNG DÙNG CHUNG
# =========================================================

def add_product_to_cart(
    cart_key,
    product,
    quantity,
    size="Không áp dụng",
    sugar="Không áp dụng",
    ice="Không áp dụng",
    temperature="Không áp dụng",
    selected_toppings=None,
    topping_price=0,
    note=""
):
    selected_toppings = selected_toppings or []
    is_drink = product["category"] == "Nước uống"

    size_price = DRINK_SIZES.get(size, 0) if is_drink else 0
    topping_price = int(topping_price) if is_drink else 0

    unit_price = (
        int(product["price"])
        + size_price
        + topping_price
    )

    item = {
        "key": uuid.uuid4().hex,
        "name": product["name"],
        "category": product["category"],
        "image_url": product.get("image_url", ""),
        "size": size,
        "size_price": size_price,
        "toppings": selected_toppings,
        "toppings_price": topping_price,
        "sugar": sugar,
        "ice": ice,
        "temperature": temperature,
        "quantity": int(quantity),
        "unit_price": unit_price,
        "line_total": unit_price * int(quantity),
        "note": str(note or "").strip()
    }

    st.session_state[cart_key].append(item)


def render_cart(cart_key, show_remove=True):
    cart = st.session_state[cart_key]

    if not cart:
        st.info("Giỏ hàng hiện đang trống.")
        return 0

    for index, item in enumerate(cart):
        with st.container(border=True):
            col_image, col_detail, col_remove = st.columns(
                [1, 3, 0.5]
            )

            image = (
                item.get("image_url")
                or CATEGORY_IMAGE_URLS.get(
                    item.get("category", "Khác"),
                    CATEGORY_IMAGE_URLS["Khác"]
                )
            )

            col_image.image(
                image,
                use_container_width=True
            )

            col_detail.markdown(
                f"**{index + 1}. {item['name']}**"
            )

            col_detail.caption(
                f"{item['category']} · {money(item['unit_price'])}/món"
            )

            if item["category"] == "Nước uống":
                col_detail.caption(
                    f"Size {item['size']} · Đường {item['sugar']} · "
                    f"{item['ice']} · {item['temperature']}"
                )
                col_detail.caption(
                    "Topping: " + (
                        ", ".join(item["toppings"]) or "Không"
                    )
                )

            if item.get("note"):
                col_detail.caption("Ghi chú: " + item["note"])

            if show_remove and col_remove.button(
                "🗑️",
                key=f"remove_{cart_key}_{item['key']}"
            ):
                cart.pop(index)
                st.rerun()

            quantity = col_detail.number_input(
                "Số lượng",
                min_value=1,
                max_value=99,
                value=int(item["quantity"]),
                key=f"quantity_{cart_key}_{item['key']}"
            )

            item["quantity"] = int(quantity)
            item["line_total"] = (
                item["unit_price"] * item["quantity"]
            )

            col_detail.markdown(
                f"**Thành tiền: {money(item['line_total'])}**"
            )

    if show_remove and st.button(
        "Xóa toàn bộ giỏ hàng",
        key=f"clear_{cart_key}",
        use_container_width=True
    ):
        st.session_state[cart_key] = []
        st.rerun()

    return sum(item["line_total"] for item in cart)


# =========================================================
# 12. THANH TOÁN NHÂN VIÊN
# =========================================================

def staff_checkout():
    cart = st.session_state.cart
    subtotal = sum(item["line_total"] for item in cart)

    st.markdown("### 💳 Thanh toán")

    discount_type = st.selectbox(
        "Giảm giá",
        ["Không giảm", "Phần trăm", "Số tiền"],
        key="staff_discount_type"
    )

    discount_value = 0

    if discount_type == "Phần trăm":
        discount_value = st.number_input(
            "Mức giảm (%)",
            min_value=0.0,
            max_value=100.0,
            value=0.0,
            key="staff_discount_percent"
        )
    elif discount_type == "Số tiền":
        discount_value = st.number_input(
            "Mức giảm (VND)",
            min_value=0,
            value=0,
            step=5000,
            key="staff_discount_amount"
        )

    surcharge = st.number_input(
        "Phụ thu (VND)",
        min_value=0,
        value=0,
        step=1000,
        key="staff_surcharge"
    )

    vat_enabled = st.checkbox(
        "Áp dụng VAT",
        value=False,
        key="staff_vat_enabled"
    )

    vat_percent = 0.0

    if vat_enabled:
        vat_percent = st.number_input(
            "VAT (%)",
            min_value=0.0,
            max_value=100.0,
            value=8.0,
            key="staff_vat_percent"
        )

    totals = calculate_total(
        subtotal,
        discount_type,
        discount_value,
        surcharge,
        vat_percent
    )

    st.markdown(
        f'<div class="metric-card">'
        f'<div class="metric-label">TỔNG THANH TOÁN</div>'
        f'<div class="metric-value">{money(totals["total"])}</div>'
        f'<div class="metric-label">Tiền hàng: {money(subtotal)}<br>'
        f'Giảm giá: {money(totals["discount"])}<br>'
        f'Phụ thu: {money(totals["surcharge"])}<br>'
        f'VAT: {money(totals["vat"])}</div></div>',
        unsafe_allow_html=True
    )

    st.write("")

    customer_name = st.text_input(
        "Tên khách hàng",
        key="staff_customer_name"
    )

    customer_phone = st.text_input(
        "Số điện thoại",
        key="staff_customer_phone"
    )

    staff = st.text_input(
        "Nhân viên",
        value="Thu ngân",
        key="staff_name"
    )

    order_note = st.text_area(
        "Ghi chú đơn hàng",
        key="staff_order_note"
    )

    payment_method = st.selectbox(
        "Phương thức thanh toán",
        PAYMENT_METHODS,
        key="staff_payment_method"
    )

    received = st.number_input(
        "Tiền khách đưa (VND)",
        min_value=0,
        value=int(totals["total"]),
        step=1000,
        key="staff_received"
    )

    change = max(0, int(received) - totals["total"])
    st.caption(f"Tiền thừa: **{money(change)}**")

    if st.button(
        "✓ XÁC NHẬN THANH TOÁN",
        type="primary",
        use_container_width=True,
        key="staff_confirm_payment"
    ):
        if not cart:
            st.error("Giỏ hàng đang trống.")
        elif received < totals["total"]:
            st.error(
                f"Khách còn thiếu {money(totals['total'] - received)}."
            )
        else:
            try:
                order_id = save_order(
                    cart,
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
                st.error(f"Không thể lưu hóa đơn: {e}")


# =========================================================
# 13. MENU ĐIỀU HƯỚNG
# =========================================================

with st.sidebar:
    st.markdown(
        "<div style='text-align:center;padding:12px 0;'>"
        "<div style='font-size:38px;'>☕</div>"
        "<div style='font-size:24px;font-weight:800;'>MỘC POS</div>"
        "<div style='font-size:11px;color:#dce7df;'>COFFEE & TEA MANAGEMENT</div>"
        "</div>",
        unsafe_allow_html=True
    )

    st.divider()

    page = st.radio(
        "ĐIỀU HƯỚNG",
        [
            "Bán hàng",
            "Giao diện khách hàng",
            "Sản phẩm",
            "Lịch sử hóa đơn",
            "Báo cáo",
            "Cài đặt",
            "Chatbot AI"
        ],
        label_visibility="collapsed"
    )

    st.divider()

    if st.button(
        "🔄 Làm mới dữ liệu",
        use_container_width=True
    ):
        refresh_catalog()
        st.rerun()

    st.markdown(
        "<div style='font-size:11px;color:#dce7df;text-align:center;'>"
        "Mộc POS · Mini Point of Sale"
        "</div>",
        unsafe_allow_html=True
    )


# =========================================================
# 14. TRANG BÁN HÀNG
# =========================================================

if page == "Bán hàng":

    show_hero(
        "Quản lý bán hàng",
        "Chọn món · Tùy chỉnh · Quản lý giỏ hàng · Thanh toán"
    )

    try:
        products = get_products()
        toppings_df = get_toppings()
    except Exception as e:
        st.error(f"Không thể tải dữ liệu: {e}")
        st.stop()

    menu_col, cart_col = st.columns([1.15, 1], gap="large")

    with menu_col:
        st.markdown("### 🍽️ Thực đơn")

        group = st.radio(
            "Danh mục",
            ["Tất cả", "Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"],
            horizontal=True,
            label_visibility="collapsed",
            key="staff_menu_group"
        )

        search = st.text_input(
            "🔍 Tìm kiếm sản phẩm",
            placeholder="Nhập tên món cần tìm...",
            key="staff_product_search"
        )

        filtered = products.copy()

        if not filtered.empty:
            if group != "Tất cả":
                filtered = filtered[
                    filtered["category"] == group
                ]

            if search:
                filtered = filtered[
                    filtered["name"].astype(str).str.contains(
                        search,
                        case=False,
                        na=False
                    )
                ]

        if filtered.empty:
            st.info("Không tìm thấy sản phẩm phù hợp.")
        else:
            st.caption(f"Hiển thị {len(filtered)} sản phẩm")

            card_cols = st.columns(3)

            for index, (_, product) in enumerate(filtered.iterrows()):
                with card_cols[index % 3]:
                    with st.container(border=True):
                        st.image(
                            safe_image(product),
                            use_container_width=True
                        )
                        st.markdown(
                            f"**{product['name']}**"
                        )
                        st.caption(
                            f"{product['category']}"
                        )
                        st.markdown(
                            f"<div class='product-price'>{money(product['price'])}</div>",
                            unsafe_allow_html=True
                        )

            product_ids = filtered["id"].tolist()

            selected_id = st.selectbox(
                "Chọn món để thêm vào giỏ",
                product_ids,
                format_func=lambda x: (
                    f"{filtered[filtered.id == x].iloc[0]['name']} · "
                    f"{money(filtered[filtered.id == x].iloc[0]['price'])}"
                ),
                key="staff_selected_product"
            )

            selected_product = filtered[
                filtered["id"] == selected_id
            ].iloc[0].to_dict()

            is_drink = selected_product["category"] == "Nước uống"

            with st.container(border=True):
                image_col, info_col = st.columns([1, 2])

                image_col.image(
                    safe_image(selected_product),
                    use_container_width=True
                )

                info_col.markdown(
                    f"### {selected_product['name']}"
                )
                info_col.markdown(
                    f"**{money(selected_product['price'])}**"
                )
                info_col.caption(selected_product["category"])

                with st.form("staff_add_item_form"):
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
                            ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"],
                            index=2
                        )

                        temperature = st.radio(
                            "Nhiệt độ",
                            ["Lạnh", "Nóng"],
                            horizontal=True
                        )

                        topping_options = {}

                        if not toppings_df.empty:
                            for _, topping in toppings_df.iterrows():
                                label = (
                                    f"{topping['name']} "
                                    f"(+{money(topping['price'])})"
                                )
                                topping_options[label] = (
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
                            "Sản phẩm đồ ăn không áp dụng size, "
                            "đường, đá hoặc topping."
                        )

                    note = st.text_input(
                        "Ghi chú món",
                        placeholder="Ví dụ: làm nóng bánh, đóng gói riêng..."
                    )

                    add = st.form_submit_button(
                        "＋ THÊM VÀO GIỎ HÀNG",
                        type="primary",
                        use_container_width=True
                    )

                    if add:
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

                        add_product_to_cart(
                            "cart",
                            selected_product,
                            quantity,
                            size,
                            sugar,
                            ice,
                            temperature,
                            topping_names,
                            topping_price,
                            note
                        )

                        st.success("Đã thêm sản phẩm vào giỏ.")
                        st.rerun()

    with cart_col:
        st.markdown("### 🛒 Giỏ hàng")

        render_cart("cart")

        st.divider()

        staff_checkout()

    if st.session_state.last_order_id:
        order = get_order(st.session_state.last_order_id)

        if order:
            st.divider()
            st.markdown("### ✅ Hóa đơn vừa tạo")

            st.success(
                f"{order['invoice_code']} · "
                f"Tổng tiền: {money(order['total'])}"
            )

            items = get_order_items(order["id"])
            pdf_data = create_pdf(order, items)

            st.download_button(
                "⬇ Tải hóa đơn PDF",
                data=pdf_data,
                file_name=f"{order['invoice_code']}.pdf",
                mime="application/pdf",
                use_container_width=True
            )

            with st.expander("Xem chi tiết hóa đơn"):
                safe_dataframe(items)


# =========================================================
# 15. GIAO DIỆN KHÁCH HÀNG
# =========================================================

elif page == "Giao diện khách hàng":

    shop_name = get_setting("shop_name", "MỘC COFFEE & TEA")

    show_hero(
        f"Chào mừng đến {shop_name}",
        "Chọn món yêu thích và gửi đơn hàng đến quầy thanh toán."
    )

    try:
        products = get_products()
        toppings_df = get_toppings()
    except Exception as e:
        st.error(f"Không thể tải thực đơn: {e}")
        st.stop()

    category = st.radio(
        "Khám phá thực đơn",
        ["Tất cả", "Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"],
        horizontal=True,
        key="customer_category"
    )

    search = st.text_input(
        "🔍 Tìm món yêu thích",
        placeholder="Bạn muốn uống hoặc ăn gì?",
        key="customer_search"
    )

    filtered = products.copy()

    if not filtered.empty:
        if category != "Tất cả":
            filtered = filtered[
                filtered["category"] == category
            ]

        if search:
            filtered = filtered[
                filtered["name"].astype(str).str.contains(
                    search,
                    case=False,
                    na=False
                )
            ]

    if filtered.empty:
        st.info("Hiện chưa có món phù hợp.")
    else:
        cols = st.columns(3)

        for index, (_, product) in enumerate(filtered.iterrows()):
            with cols[index % 3]:
                with st.container(border=True):
                    st.image(
                        safe_image(product),
                        use_container_width=True
                    )
                    st.markdown(f"**{product['name']}**")
                    st.caption(product["category"])
                    st.markdown(
                        f"<div class='product-price'>{money(product['price'])}</div>",
                        unsafe_allow_html=True
                    )

        selected_id = st.selectbox(
            "Chọn món",
            filtered["id"].tolist(),
            format_func=lambda x: (
                f"{filtered[filtered.id == x].iloc[0]['name']} · "
                f"{money(filtered[filtered.id == x].iloc[0]['price'])}"
            ),
            key="customer_selected_product"
        )

        product = filtered[
            filtered["id"] == selected_id
        ].iloc[0].to_dict()

        is_drink = product["category"] == "Nước uống"

        with st.container(border=True):
            img_col, detail_col = st.columns([1, 2])

            img_col.image(
                safe_image(product),
                use_container_width=True
            )

            detail_col.markdown(f"### {product['name']}")
            detail_col.markdown(f"**{money(product['price'])}**")

            with st.form("customer_add_form"):
                quantity = st.number_input(
                    "Số lượng",
                    min_value=1,
                    max_value=20,
                    value=1
                )

                if is_drink:
                    c1, c2 = st.columns(2)

                    size = c1.selectbox(
                        "Size",
                        list(DRINK_SIZES.keys())
                    )

                    sugar = c2.selectbox(
                        "Đường",
                        ["0%", "25%", "50%", "75%", "100%"],
                        index=2
                    )

                    ice = st.selectbox(
                        "Đá",
                        ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"],
                        index=2
                    )

                    temperature = st.radio(
                        "Nhiệt độ",
                        ["Lạnh", "Nóng"],
                        horizontal=True
                    )

                    topping_options = {}

                    for _, topping in toppings_df.iterrows():
                        label = (
                            f"{topping['name']} "
                            f"(+{money(topping['price'])})"
                        )
                        topping_options[label] = (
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
                        "Món ăn không cần chọn size, đường, đá hoặc topping."
                    )

                note = st.text_input(
                    "Ghi chú",
                    placeholder="Yêu cầu thêm cho món..."
                )

                add = st.form_submit_button(
                    "＋ Thêm vào đơn",
                    type="primary",
                    use_container_width=True
                )

                if add:
                    topping_list = [
                        topping_options[x]
                        for x in selected_toppings
                    ]

                    add_product_to_cart(
                        "customer_cart",
                        product,
                        quantity,
                        size,
                        sugar,
                        ice,
                        temperature,
                        [x[0] for x in topping_list],
                        sum(x[1] for x in topping_list),
                        note
                    )

                    st.success("Đã thêm vào đơn hàng.")
                    st.rerun()

    st.divider()
    st.markdown("### 🛍️ Đơn hàng của bạn")

    customer_subtotal = render_cart("customer_cart")

    if st.session_state.customer_cart:
        st.markdown(
            f"### Tổng tạm tính: {money(customer_subtotal)}"
        )

        customer_name = st.text_input(
            "Tên khách hàng",
            key="customer_order_name"
        )

        customer_phone = st.text_input(
            "Số điện thoại",
            key="customer_order_phone"
        )

        customer_note = st.text_area(
            "Ghi chú đơn hàng",
            key="customer_order_note"
        )

        if st.button(
            "GỬI ĐƠN HÀNG ĐẾN QUẦY",
            type="primary",
            use_container_width=True
        ):
            if not customer_name.strip():
                st.warning("Vui lòng nhập tên khách hàng.")
            else:
                try:
                    totals = calculate_total(
                        customer_subtotal,
                        "Không giảm",
                        0,
                        0,
                        0
                    )

                    order_id = save_order(
                        st.session_state.customer_cart,
                        customer_name,
                        customer_phone,
                        "Đơn từ giao diện khách hàng",
                        customer_note,
                        totals,
                        "Không giảm",
                        0,
                        0,
                        totals["total"],
                        "Thanh toán tại quầy"
                    )

                    st.session_state.customer_last_order = order_id
                    st.session_state.customer_cart = []

                    st.success(
                        "Đã gửi đơn hàng thành công. "
                        "Vui lòng thanh toán tại quầy."
                    )
                    st.rerun()

                except Exception as e:
                    st.error(f"Không thể gửi đơn hàng: {e}")

    if st.session_state.customer_last_order:
        customer_order = get_order(
            st.session_state.customer_last_order
        )

        if customer_order:
            st.success(
                f"Đơn hàng: {customer_order['invoice_code']} · "
                f"{money(customer_order['total'])}"
            )
            st.caption(
                "Đơn hàng đã được ghi nhận trong hệ thống."
            )


# =========================================================
# 16. QUẢN LÝ SẢN PHẨM VÀ TOPPING
# =========================================================

elif page == "Sản phẩm":

    show_hero(
        "Quản lý sản phẩm",
        "Quản lý thực đơn, giá bán, hình ảnh và topping."
    )

    tab1, tab2 = st.tabs([
        "🍽️ Sản phẩm",
        "🧋 Topping"
    ])

    with tab1:
        all_products = get_products(active_only=False)

        if all_products.empty:
            st.info("Chưa có sản phẩm.")
        else:
            display = all_products.copy()
            if "active" in display.columns:
                display["active"] = display["active"].apply(
                    lambda x: "Đang bán" if active_value(x) else "Ngừng bán"
                )

            safe_dataframe(
                display,
                ["id", "name", "category", "price", "active", "image_url"]
            )

        st.divider()

        with st.expander("＋ Thêm sản phẩm mới", expanded=False):
            with st.form("new_product_form"):
                name = st.text_input("Tên sản phẩm")

                category = st.selectbox(
                    "Danh mục",
                    CATEGORIES
                )

                price = st.number_input(
                    "Giá bán (VND)",
                    min_value=0,
                    value=30000,
                    step=1000
                )

                image_url = st.text_input(
                    "Đường dẫn ảnh",
                    placeholder="https://..."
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
                            supabase.table("products").insert({
                                "name": name.strip(),
                                "category": category,
                                "price": int(price),
                                "active": 1,
                                "image_url": (
                                    image_url.strip()
                                    or PRODUCT_IMAGE_URLS.get(
                                        name.strip(),
                                        CATEGORY_IMAGE_URLS.get(category, "")
                                    )
                                )
                            }).execute()

                            refresh_catalog()
                            st.success("Đã thêm sản phẩm.")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Lỗi thêm sản phẩm: {e}")

        with st.expander("✏️ Chỉnh sửa sản phẩm"):
            if not all_products.empty:
                product_id = st.selectbox(
                    "Chọn sản phẩm cần sửa",
                    all_products["id"].tolist(),
                    format_func=lambda x: all_products[
                        all_products.id == x
                    ].iloc[0]["name"],
                    key="edit_product_id"
                )

                product = all_products[
                    all_products.id == product_id
                ].iloc[0].to_dict()

                st.image(
                    safe_image(product),
                    width=220
                )

                with st.form("edit_product_form"):
                    new_name = st.text_input(
                        "Tên sản phẩm",
                        value=str(product["name"])
                    )

                    old_category = product.get("category", "Khác")

                    new_category = st.selectbox(
                        "Danh mục",
                        CATEGORIES,
                        index=(
                            CATEGORIES.index(old_category)
                            if old_category in CATEGORIES else 0
                        )
                    )

                    new_price = st.number_input(
                        "Giá bán",
                        min_value=0,
                        value=int(product["price"]),
                        step=1000
                    )

                    active = st.checkbox(
                        "Đang kinh doanh",
                        value=active_value(product.get("active", 1))
                    )

                    new_image = st.text_input(
                        "Đường dẫn ảnh",
                        value=str(product.get("image_url") or "")
                    )

                    save = st.form_submit_button(
                        "Lưu thay đổi",
                        type="primary"
                    )

                    if save:
                        if not new_name.strip():
                            st.error("Tên sản phẩm không được để trống.")
                        else:
                            try:
                                supabase.table("products").update({
                                    "name": new_name.strip(),
                                    "category": new_category,
                                    "price": int(new_price),
                                    "active": 1 if active else 0,
                                    "image_url": new_image.strip()
                                }).eq("id", product_id).execute()

                                refresh_catalog()
                                st.success("Đã cập nhật sản phẩm.")
                                st.rerun()

                            except Exception as e:
                                st.error(f"Lỗi cập nhật: {e}")

                confirm_delete = st.checkbox(
                    "Tôi xác nhận muốn xóa sản phẩm này",
                    key="confirm_delete_product"
                )

                if st.button(
                    "Xóa sản phẩm",
                    key="delete_product_button",
                    disabled=not confirm_delete
                ):
                    try:
                        supabase.table("products").delete().eq(
                            "id", product_id
                        ).execute()

                        refresh_catalog()
                        st.success("Đã xóa sản phẩm.")
                        st.rerun()

                    except Exception as e:
                        st.error(f"Lỗi xóa sản phẩm: {e}")

    with tab2:
        all_toppings = get_toppings(active_only=False)

        safe_dataframe(
            all_toppings,
            ["id", "name", "price", "active"]
        )

        with st.expander("＋ Thêm topping"):
            with st.form("new_topping_form"):
                topping_name = st.text_input("Tên topping")

                topping_price = st.number_input(
                    "Giá topping",
                    min_value=0,
                    value=7000,
                    step=1000
                )

                add_topping = st.form_submit_button(
                    "Thêm topping",
                    type="primary"
                )

                if add_topping:
                    if not topping_name.strip():
                        st.error("Vui lòng nhập tên topping.")
                    else:
                        try:
                            supabase.table("toppings").insert({
                                "name": topping_name.strip(),
                                "price": int(topping_price),
                                "active": 1
                            }).execute()

                            refresh_catalog()
                            st.success("Đã thêm topping.")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Không thể thêm topping: {e}")

        with st.expander("✏️ Sửa topping"):
            if not all_toppings.empty:
                topping_id = st.selectbox(
                    "Chọn topping",
                    all_toppings["id"].tolist(),
                    format_func=lambda x: all_toppings[
                        all_toppings.id == x
                    ].iloc[0]["name"],
                    key="edit_topping_id"
                )

                topping = all_toppings[
                    all_toppings.id == topping_id
                ].iloc[0].to_dict()

                with st.form("edit_topping_form"):
                    new_name = st.text_input(
                        "Tên topping",
                        value=str(topping["name"])
                    )

                    new_price = st.number_input(
                        "Giá",
                        min_value=0,
                        value=int(topping["price"]),
                        step=1000
                    )

                    active = st.checkbox(
                        "Đang bán",
                        value=active_value(topping.get("active", 1))
                    )

                    save = st.form_submit_button(
                        "Lưu topping",
                        type="primary"
                    )

                    if save:
                        try:
                            supabase.table("toppings").update({
                                "name": new_name.strip(),
                                "price": int(new_price),
                                "active": 1 if active else 0
                            }).eq("id", topping_id).execute()

                            refresh_catalog()
                            st.success("Đã cập nhật topping.")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Lỗi cập nhật topping: {e}")

                confirm_delete = st.checkbox(
                    "Xác nhận xóa topping",
                    key="confirm_delete_topping"
                )

                if st.button(
                    "Xóa topping",
                    key="delete_topping_button",
                    disabled=not confirm_delete
                ):
                    try:
                        supabase.table("toppings").delete().eq(
                            "id", topping_id
                        ).execute()

                        refresh_catalog()
                        st.success("Đã xóa topping.")
                        st.rerun()

                    except Exception as e:
                        st.error(f"Lỗi xóa topping: {e}")


# =========================================================
# 17. LỊCH SỬ HÓA ĐƠN
# =========================================================

elif page == "Lịch sử hóa đơn":

    show_hero(
        "Lịch sử hóa đơn",
        "Tra cứu giao dịch, xem chi tiết và tải lại hóa đơn."
    )

    col1, col2 = st.columns(2)

    start_date = col1.date_input(
        "Từ ngày",
        value=date.today() - timedelta(days=30)
    )

    end_date = col2.date_input(
        "Đến ngày",
        value=date.today()
    )

    keyword = st.text_input(
        "Tìm mã hóa đơn hoặc tên khách hàng"
    )

    if start_date > end_date:
        st.error("Ngày bắt đầu không thể lớn hơn ngày kết thúc.")
        st.stop()

    try:
        orders = get_all_orders()
    except Exception as e:
        st.error(f"Không thể tải hóa đơn: {e}")
        orders = pd.DataFrame()

    if not orders.empty:
        orders["_date"] = pd.to_datetime(
            orders["created_at"],
            errors="coerce"
        ).dt.date

        orders = orders[
            (orders["_date"] >= start_date)
            & (orders["_date"] <= end_date)
        ]

        if keyword:
            mask = (
                orders["invoice_code"].astype(str).str.contains(
                    keyword,
                    case=False,
                    na=False
                )
            )

            if "customer_name" in orders.columns:
                mask = mask | orders["customer_name"].astype(
                    str
                ).str.contains(
                    keyword,
                    case=False,
                    na=False
                )

            orders = orders[mask]

    if orders.empty:
        st.info("Không tìm thấy hóa đơn trong khoảng thời gian này.")
    else:
        st.markdown(f"**Tìm thấy {len(orders)} hóa đơn**")

        display = orders.copy()

        safe_dataframe(
            display,
            [
                "invoice_code",
                "created_at",
                "customer_name",
                "total",
                "payment_method"
            ]
        )

        selected_code = st.selectbox(
            "Chọn hóa đơn để xem chi tiết",
            orders["invoice_code"].tolist()
        )

        selected_order = orders[
            orders["invoice_code"] == selected_code
        ].iloc[0].to_dict()

        st.divider()
        st.markdown(f"### Hóa đơn {selected_code}")

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Tổng thanh toán",
            money(selected_order.get("total", 0))
        )

        c2.metric(
            "Khách hàng",
            selected_order.get("customer_name") or "Khách lẻ"
        )

        c3.metric(
            "Phương thức",
            selected_order.get("payment_method", "—")
        )

        st.write(
            f"Thời gian: {selected_order.get('created_at', '')}"
        )

        items = get_order_items(selected_order["id"])

        st.markdown("#### Chi tiết sản phẩm")
        safe_dataframe(
            items,
            [
                "product_name",
                "category",
                "size",
                "toppings",
                "quantity",
                "unit_price",
                "line_total",
                "note"
            ]
        )

        pdf_data = create_pdf(selected_order, items)

        st.download_button(
            "⬇ Tải hóa đơn PDF",
            data=pdf_data,
            file_name=f"{selected_code}.pdf",
            mime="application/pdf",
            use_container_width=True
        )


# =========================================================
# 18. BÁO CÁO DOANH THU
# =========================================================

elif page == "Báo cáo":

    show_hero(
        "Báo cáo doanh thu",
        "Theo dõi tình hình kinh doanh và hiệu quả bán hàng."
    )

    period = st.selectbox(
        "Khoảng thời gian",
        ["Hôm nay", "7 ngày gần nhất", "Tháng này", "Năm nay", "Tất cả"]
    )

    today = date.today()

    if period == "Hôm nay":
        start = today
    elif period == "7 ngày gần nhất":
        start = today - timedelta(days=6)
    elif period == "Tháng này":
        start = today.replace(day=1)
    elif period == "Năm nay":
        start = today.replace(month=1, day=1)
    else:
        start = date(2000, 1, 1)

    try:
        report = get_all_orders()
    except Exception as e:
        st.error(f"Không thể tải báo cáo: {e}")
        report = pd.DataFrame()

    if not report.empty:
        report["_datetime"] = pd.to_datetime(
            report["created_at"],
            errors="coerce"
        )

        report["_date"] = report["_datetime"].dt.date

        report = report[
            report["_date"] >= start
        ]

    if report.empty:
        st.info("Chưa có dữ liệu doanh thu trong khoảng thời gian này.")
    else:
        revenue = int(report["total"].fillna(0).sum())
        count = len(report)
        average = int(revenue / count) if count else 0

        c1, c2, c3 = st.columns(3)

        with c1:
            show_metric(
                "Tổng doanh thu",
                money(revenue),
                period
            )

        with c2:
            show_metric(
                "Số hóa đơn",
                f"{count:,}",
                "Giao dịch thành công"
            )

        with c3:
            show_metric(
                "Trung bình / hóa đơn",
                money(average),
                "Giá trị đơn trung bình"
            )

        st.divider()

        report["Ngày"] = report["_datetime"].dt.strftime("%d/%m/%Y")

        daily = report.groupby(
            "Ngày",
            as_index=False
        )["total"].sum()

        daily.columns = ["Ngày", "Doanh thu"]

        st.markdown("### 📈 Doanh thu theo ngày")
        st.bar_chart(
            daily.set_index("Ngày"),
            use_container_width=True
        )

        st.markdown("### 💳 Phương thức thanh toán")

        payment = report.groupby(
            "payment_method",
            as_index=False
        )["total"].sum()

        payment.columns = ["Phương thức", "Doanh thu"]

        st.dataframe(
            payment,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### 🧾 Danh sách hóa đơn")

        safe_dataframe(
            report,
            [
                "invoice_code",
                "created_at",
                "customer_name",
                "total",
                "payment_method"
            ]
        )

        csv_data = report.drop(
            columns=["_datetime", "_date"],
            errors="ignore"
        ).to_csv(
            index=False,
            encoding="utf-8-sig"
        ).encode("utf-8-sig")

        st.download_button(
            "⬇ Xuất báo cáo CSV",
            data=csv_data,
            file_name=f"moc_pos_report_{today.isoformat()}.csv",
            mime="text/csv",
            use_container_width=True
        )


# =========================================================
# 19. CÀI ĐẶT CỬA HÀNG
# =========================================================

elif page == "Cài đặt":

    show_hero(
        "Cài đặt cửa hàng",
        "Quản lý thông tin thương hiệu và nội dung hóa đơn."
    )

    st.markdown("### 🏡 Thông tin cửa hàng")

    with st.form("shop_settings_form"):
        shop_name = st.text_input(
            "Tên cửa hàng",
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
            type="primary",
            use_container_width=True
        )

        if save:
            if not shop_name.strip():
                st.error("Tên cửa hàng không được để trống.")
            else:
                try:
                    save_setting("shop_name", shop_name.strip())
                    save_setting("shop_address", shop_address.strip())
                    save_setting("shop_phone", shop_phone.strip())

                    st.success("Đã lưu thông tin cửa hàng.")

                except Exception as e:
                    st.error(f"Không thể lưu cài đặt: {e}")

    st.divider()

    st.markdown("### 🔐 Trạng thái kết nối")

    col1, col2 = st.columns(2)

    col1.success("Supabase đã kết nối")

    if get_secret("GEMINI_API_KEY"):
        col2.success("Gemini API đã được cấu hình")
    else:
        col2.warning("Chưa cấu hình Gemini API")


# =========================================================
# 20. CHATBOT AI GEMINI
# =========================================================

elif page == "Chatbot AI":

    show_hero(
        "Trợ lý AI Mộc POS",
        "Tư vấn menu, chăm sóc khách hàng, marketing và vận hành quán."
    )

    api_key = get_secret("GEMINI_API_KEY")

    left, right = st.columns([5, 1])

    with left:
        st.caption(f"Model: {GEMINI_MODEL}")

    with right:
        if st.button("Xóa hội thoại"):
            st.session_state.gemini_chat_history = []
            st.rerun()

    if not api_key:
        st.warning(
            "Chưa cấu hình GEMINI_API_KEY. "
            "Hãy thêm key trong Streamlit Secrets."
        )

    try:
        menu_df = get_products(active_only=True)

        if not menu_df.empty:
            menu_context = "\n".join(
                f"- {row['name']} | "
                f"Danh mục: {row['category']} | "
                f"Giá: {int(row['price']):,} VND"
                for _, row in menu_df.iterrows()
            )
        else:
            menu_context = "Chưa có sản phẩm trong menu."

    except Exception:
        menu_context = "Không đọc được menu hiện tại."

    system_instruction = f"""
Bạn là Mộc AI, trợ lý thông minh cho cửa hàng cà phê và trà sữa Mộc.

Nhiệm vụ:
- Tư vấn món uống theo khẩu vị.
- Giải thích các món trong menu.
- Gợi ý combo đồ uống và bánh.
- Viết nội dung quảng cáo.
- Đề xuất chương trình khuyến mãi.
- Hỗ trợ chăm sóc khách hàng.
- Tư vấn vận hành cửa hàng.
- Gợi ý cải thiện trải nghiệm khách hàng.

Quy tắc:
1. Luôn trả lời bằng tiếng Việt.
2. Thân thiện, dễ hiểu, thực tế.
3. Không tự bịa giá bán hoặc sản phẩm.
4. Không tự nhận đã thanh toán hoặc chỉnh sửa dữ liệu.
5. Khi tư vấn món, ưu tiên sản phẩm có trong menu.
6. Trình bày rõ ràng, không trả lời quá dài nếu không cần thiết.

MENU HIỆN TẠI:
{menu_context}
"""

    for message in st.session_state.gemini_chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input(
        "Nhập câu hỏi cho Mộc AI..."
    )

    if prompt:
        st.session_state.gemini_chat_history.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            if not api_key:
                answer = (
                    "Bạn chưa cấu hình GEMINI_API_KEY "
                    "trong Streamlit Secrets."
                )
                st.warning(answer)
            else:
                try:
                    client = genai.Client(api_key=api_key)

                    contents = []

                    for item in st.session_state.gemini_chat_history[-20:]:
                        contents.append({
                            "role": (
                                "user"
                                if item["role"] == "user"
                                else "model"
                            ),
                            "parts": [{
                                "text": item["content"]
                            }]
                        })

                    with st.spinner("Mộc AI đang suy nghĩ..."):
                        response = client.models.generate_content(
                            model=GEMINI_MODEL,
                            contents=contents,
                            config={
                                "system_instruction": system_instruction,
                                "temperature": 0.7
                            }
                        )

                    answer = response.text or (
                        "Mình chưa tạo được câu trả lời. "
                        "Bạn thử diễn đạt lại nhé."
                    )

                    st.markdown(answer)

                except Exception as e:
                    answer = f"Không thể kết nối Gemini: {e}"
                    st.error(answer)

        st.session_state.gemini_chat_history.append({
            "role": "assistant",
            "content": answer
        })


# =========================================================
# 21. CHÂN TRANG
# =========================================================

st.markdown(
    "<div class='footer-moc'>"
    "☕ MỘC POS · COFFEE & TEA · Quản lý bán hàng"
    "</div>",
    unsafe_allow_html=True
)
