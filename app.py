# -*- coding: utf-8 -*-
import os
import uuid
import html
from datetime import datetime, date, timedelta
from io import BytesIO

import pandas as pd
import streamlit as st
from supabase import create_client
from google import genai

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


# =========================================================
# 1. CẤU HÌNH
# =========================================================

st.set_page_config(
    page_title="Mộc POS",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

GEMINI_MODEL = "gemini-3.5-flash-lite"

CATEGORIES = ["Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"]
DRINK_SIZES = {"S": 0, "M": 5000, "L": 10000}
PAYMENT_METHODS = ["Tiền mặt", "Chuyển khoản", "Thẻ", "Khác"]
ORDER_STATUSES = ["Mới", "Đang pha chế", "Hoàn thành", "Đã hủy"]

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


# =========================================================
# 2. KẾT NỐI VÀ SECRETS
# =========================================================

def get_secret(name, default=""):
    try:
        value = st.secrets.get(name, default)
        if value:
            return value
    except Exception:
        pass
    return os.getenv(name, default)


SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")
STAFF_PIN = str(get_secret("STAFF_PIN", ""))

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Thiếu SUPABASE_URL hoặc SUPABASE_KEY trong Streamlit Secrets.")
    st.stop()

if not STAFF_PIN:
    st.error("Bạn chưa cấu hình STAFF_PIN trong Streamlit Secrets.")
    st.stop()

try:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    supabase.table("products").select("id").limit(1).execute()
except Exception as e:
    st.error(f"Không thể kết nối Supabase: {e}")
    st.stop()


# =========================================================
# 3. GIAO DIỆN MỘC
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif;
}

.stApp {
    background: #f7f7f4;
}

/* SIDEBAR */
section[data-testid="stSidebar"] {
    background: #203b35;
}

section[data-testid="stSidebar"] * {
    color: white !important;
}

/* HERO */
.hero {
    background: linear-gradient(115deg, #203b35, #42665a);
    color: white;
    padding: 25px;
    border-radius: 16px;
    margin-bottom: 20px;
}

.hero h1 {
    color: white !important;
    margin: 0;
    font-size: 27px;
}

.hero p {
    color: #e1ebe5 !important;
    margin-bottom: 0;
}

/* METRIC */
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

/* BUTTON */
div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: #315b4d !important;
    border-color: #315b4d !important;
    color: #ffffff !important;
    border-radius: 10px;
}

div[data-testid="stButton"] button,
div[data-testid="stFormSubmitButton"] button {
    border-radius: 10px;
}

/* INPUT - MAIN PAGE */
.stTextInput input,
.stNumberInput input,
.stDateInput input,
.stTimeInput input,
.stTextArea textarea,
[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea {
    background-color: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
    caret-color: #173b32 !important;
    opacity: 1 !important;
}

/* INPUT PLACEHOLDER */
.stTextInput input::placeholder,
.stNumberInput input::placeholder,
.stTextArea textarea::placeholder,
[data-baseweb="input"] input::placeholder,
[data-baseweb="textarea"] textarea::placeholder {
    color: #778780 !important;
    -webkit-text-fill-color: #778780 !important;
    opacity: 1 !important;
}

/* INPUT LABEL */
.stTextInput label,
.stNumberInput label,
.stDateInput label,
.stTimeInput label,
.stTextArea label,
.stSelectbox label {
    color: #244b40 !important;
}

/* INPUT BORDER */
.stTextInput [data-baseweb="input"],
.stNumberInput [data-baseweb="input"],
.stDateInput [data-baseweb="input"],
.stTimeInput [data-baseweb="input"],
.stTextArea [data-baseweb="textarea"] {
    border: 1px solid #b8c9c1 !important;
    border-radius: 9px !important;
}

/* INPUT FOCUS */
.stTextInput input:focus,
.stNumberInput input:focus,
.stTextArea textarea:focus {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
    border-color: #39735f !important;
    box-shadow: 0 0 0 2px rgba(57, 115, 95, 0.15) !important;
}

/* INPUT HOVER */
.stTextInput input:hover,
.stNumberInput input:hover,
.stTextArea textarea:hover {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}

/* SELECTBOX */
[data-baseweb="select"] > div {
    background-color: #ffffff !important;
}

[data-baseweb="select"] input,
[data-baseweb="select"] span,
[data-baseweb="select"] div {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}

/* SELECTBOX DROPDOWN */
[data-baseweb="popover"],
[data-baseweb="menu"],
[role="listbox"],
[role="option"] {
    background-color: #ffffff !important;
    color: #173b32 !important;
}

[role="option"] * {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}

/* SIDEBAR INPUT */
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea,
section[data-testid="stSidebar"] [data-baseweb="input"] input,
section[data-testid="stSidebar"] [data-baseweb="textarea"] textarea,
section[data-testid="stSidebar"] [data-baseweb="select"] input {
    background-color: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
    caret-color: #173b32 !important;
    opacity: 1 !important;
}

/* SIDEBAR PLACEHOLDER */
section[data-testid="stSidebar"] input::placeholder,
section[data-testid="stSidebar"] textarea::placeholder {
    color: #778780 !important;
    -webkit-text-fill-color: #778780 !important;
    opacity: 1 !important;
}

/* SIDEBAR LABEL */
section[data-testid="stSidebar"] .stTextInput label,
section[data-testid="stSidebar"] .stNumberInput label,
section[data-testid="stSidebar"] .stSelectbox label,
section[data-testid="stSidebar"] .stTextArea label {
    color: #ffffff !important;
}

/* CHECKBOX / RADIO */
.stCheckbox label,
.stRadio label {
    color: #244b40 !important;
}

/* DATAFRAME */
[data-testid="stDataFrame"] {
    border: 1px solid #e5e8e1;
    border-radius: 10px;
}

/* EXPANDER */
[data-testid="stExpander"] {
    border: 1px solid #e5e8e1;
    border-radius: 10px;
}

/* FILE UPLOADER */
[data-testid="stFileUploader"] {
    background: #ffffff;
    border-radius: 10px;
}

/* FORM */
[data-testid="stForm"] {
    border: 1px solid #e5e8e1;
    border-radius: 12px;
    padding: 16px;
}

/* ALERT */
[data-testid="stAlert"] {
    border-radius: 10px;
}

/* MOBILE */
@media (max-width: 768px) {
    .hero {
        padding: 18px;
    }

    .hero h1 {
        font-size: 22px;
    }
}
</style>
""", unsafe_allow_html=True)
""", unsafe_allow_html=True)


# =========================================================
# 4. HÀM DÙNG CHUNG
# =========================================================

def money(value):
    return f"{int(value or 0):,}".replace(",", ".") + " đ"


def safe_image(product):
    image = product.get("image_url")
    if image:
        return image
    return PRODUCT_IMAGE_URLS.get(
        product.get("name", ""),
        CATEGORY_IMAGE_URLS.get(
            product.get("category", "Khác"),
            CATEGORY_IMAGE_URLS["Khác"]
        )
    )


def get_products(active_only=True):
    query = supabase.table("products").select("*")
    if active_only:
        query = query.eq("active", 1)
    result = query.order("name").execute()
    return pd.DataFrame(result.data or [])


def get_toppings(active_only=True):
    query = supabase.table("toppings").select("*")
    if active_only:
        query = query.eq("active", 1)
    result = query.order("name").execute()
    return pd.DataFrame(result.data or [])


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
        {"setting_key": key, "setting_value": str(value)},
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


def get_orders():
    result = (
        supabase.table("orders")
        .select("*")
        .order("id", desc=True)
        .execute()
    )
    return pd.DataFrame(result.data or [])


def calculate_total(subtotal, discount_type, discount_value, surcharge, vat_percent):
    subtotal = max(0, int(subtotal))

    if discount_type == "Phần trăm":
        discount = round(subtotal * min(max(float(discount_value), 0), 100) / 100)
    elif discount_type == "Số tiền":
        discount = min(subtotal, max(0, int(discount_value)))
    else:
        discount = 0

    surcharge = max(0, int(surcharge))
    before_vat = max(0, subtotal - discount + surcharge)
    vat = round(before_vat * min(max(float(vat_percent), 0), 100) / 100)

    return {
        "subtotal": subtotal,
        "discount": discount,
        "surcharge": surcharge,
        "vat": vat,
        "total": before_vat + vat
    }


def make_invoice_code():
    return (
        "MOC-" + datetime.now().strftime("%y%m%d-%H%M%S")
        + "-" + uuid.uuid4().hex[:4].upper()
    )


# =========================================================
# 5. KHỞI TẠO DỮ LIỆU
# =========================================================

def init_data():
    existing = supabase.table("products").select("id").limit(1).execute()

    if not existing.data:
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

        rows = [{
            "name": name,
            "category": category,
            "price": price,
            "active": 1,
            "image_url": PRODUCT_IMAGE_URLS.get(
                name, CATEGORY_IMAGE_URLS.get(category, "")
            )
        } for name, category, price in samples]

        supabase.table("products").insert(rows).execute()

    existing_toppings = supabase.table("toppings").select("id").limit(1).execute()

    if not existing_toppings.data:
        rows = [
            {"name": "Trân châu đen", "price": 7000, "active": 1},
            {"name": "Trân châu trắng", "price": 7000, "active": 1},
            {"name": "Thạch trái cây", "price": 6000, "active": 1},
            {"name": "Pudding trứng", "price": 8000, "active": 1},
            {"name": "Kem cheese", "price": 10000, "active": 1},
            {"name": "Shot espresso", "price": 10000, "active": 1}
        ]
        supabase.table("toppings").insert(rows).execute()

    defaults = {
        "shop_name": "MỘC COFFEE & TEA",
        "shop_address": "",
        "shop_phone": ""
    }

    for key, value in defaults.items():
        save_setting(key, get_setting(key, value) or value)


try:
    init_data()
except Exception as e:
    st.error(f"Lỗi khởi tạo dữ liệu: {e}")
    st.stop()


# =========================================================
# 6. SESSION STATE VÀ CHẾ ĐỘ ĐĂNG NHẬP
# =========================================================

if "mode" not in st.session_state:
    st.session_state.mode = "customer"

if "staff_authenticated" not in st.session_state:
    st.session_state.staff_authenticated = False

if "cart" not in st.session_state:
    st.session_state.cart = []

if "customer_cart" not in st.session_state:
    st.session_state.customer_cart = []

if "last_order_id" not in st.session_state:
    st.session_state.last_order_id = None

if "gemini_chat_history" not in st.session_state:
    st.session_state.gemini_chat_history = []


# =========================================================
# 7. LƯU ĐƠN HÀNG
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
    payment_method,
    order_status="Hoàn thành"
):
    if not cart:
        raise ValueError("Giỏ hàng đang trống.")

    if received < totals["total"]:
        raise ValueError("Số tiền khách đưa chưa đủ.")

    invoice_code = make_invoice_code()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    order_data = {
        "invoice_code": invoice_code,
        "created_at": now,
        "customer_name": customer_name,
        "customer_phone": customer_phone,
        "staff": staff,
        "note": note,
        "subtotal": totals["subtotal"],
        "discount_type": discount_type,
        "discount_value": float(discount_value),
        "discount_amount": totals["discount"],
        "surcharge": totals["surcharge"],
        "vat_percent": float(vat_percent),
        "vat_amount": totals["vat"],
        "total": totals["total"],
        "received": int(received),
        "change_amount": int(received) - totals["total"],
        "payment_method": payment_method,
        "order_status": order_status
    }

    result = supabase.table("orders").insert(order_data).execute()

    if not result.data:
        raise RuntimeError("Không nhận được dữ liệu hóa đơn.")

    order_id = result.data[0]["id"]
    item_rows = []

    for item in cart:
        item_rows.append({
            "order_id": order_id,
            "product_name": item["name"],
            "category": item["category"],
            "size": item["size"],
            "size_price": item["size_price"],
            "toppings": ", ".join(item["toppings"]) or "Không",
            "toppings_price": item["toppings_price"],
            "sugar": item["sugar"],
            "ice": item["ice"],
            "temperature": item["temperature"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "line_total": item["line_total"],
            "note": item["note"]
        })

    supabase.table("order_items").insert(item_rows).execute()
    return order_id


def save_customer_order(cart, customer_name, customer_phone, note):
    if not cart:
        raise ValueError("Giỏ hàng đang trống.")

    subtotal = sum(int(item["line_total"]) for item in cart)
    invoice_code = make_invoice_code()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    order_data = {
        "invoice_code": invoice_code,
        "created_at": now,
        "customer_name": customer_name or "Khách đặt online",
        "customer_phone": customer_phone,
        "staff": "Đặt hàng trực tuyến",
        "note": note,
        "subtotal": subtotal,
        "discount_type": "Không giảm",
        "discount_value": 0,
        "discount_amount": 0,
        "surcharge": 0,
        "vat_percent": 0,
        "vat_amount": 0,
        "total": subtotal,
        "received": 0,
        "change_amount": 0,
        "payment_method": "Thanh toán tại quầy",
        "order_status": "Mới"
    }

    result = supabase.table("orders").insert(order_data).execute()

    if not result.data:
        raise RuntimeError("Không thể tạo đơn hàng.")

    order_id = result.data[0]["id"]
    item_rows = []

    for item in cart:
        item_rows.append({
            "order_id": order_id,
            "product_name": item["name"],
            "category": item["category"],
            "size": item["size"],
            "size_price": item["size_price"],
            "toppings": ", ".join(item["toppings"]) or "Không",
            "toppings_price": item["toppings_price"],
            "sugar": item["sugar"],
            "ice": item["ice"],
            "temperature": item["temperature"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "line_total": item["line_total"],
            "note": item["note"]
        })

    supabase.table("order_items").insert(item_rows).execute()
    return order_id


# =========================================================
# 8. HÓA ĐƠN PDF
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
                pdfmetrics.registerFont(TTFont("MocFont", regular_path))
                regular_font = "MocFont"
                if os.path.exists(bold_path):
                    pdfmetrics.registerFont(TTFont("MocFontBold", bold_path))
                    bold_font = "MocFontBold"
                break
            except Exception:
                pass

    title_style = ParagraphStyle(
        "MocTitle",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=18,
        alignment=1,
        textColor=colors.HexColor("#203b35")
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

    shop_name = html.escape(get_setting("shop_name", "MỘC COFFEE & TEA"))
    shop_address = html.escape(get_setting("shop_address", ""))
    shop_phone = html.escape(get_setting("shop_phone", ""))

    story = [
        Paragraph(shop_name, title_style),
        Paragraph(shop_address or " ", center_style),
        Paragraph(f"Điện thoại: {shop_phone}" if shop_phone else " ", center_style),
        Spacer(1, 8 * mm),
        Paragraph("HÓA ĐƠN THANH TOÁN", title_style),
        Spacer(1, 5 * mm),
        Paragraph(f"Mã hóa đơn: {html.escape(str(order.get('invoice_code', '')))}", normal_style),
        Paragraph(f"Thời gian: {html.escape(str(order.get('created_at', '')))}", normal_style),
        Paragraph(f"Khách hàng: {html.escape(str(order.get('customer_name') or 'Khách lẻ'))}", normal_style),
        Paragraph(f"Nhân viên: {html.escape(str(order.get('staff') or '—'))}", normal_style),
        Spacer(1, 5 * mm)
    ]

    rows = [["Tên món", "SL", "Đơn giá", "Thành tiền"]]

    if not items.empty:
        for _, item in items.iterrows():
            detail = (
                f"<b>{html.escape(str(item['product_name']))}</b><br/>"
                f"Nhóm: {html.escape(str(item.get('category') or ''))}<br/>"
                f"Size: {html.escape(str(item.get('size') or 'Không áp dụng'))}<br/>"
                f"Topping: {html.escape(str(item.get('toppings') or 'Không'))}<br/>"
                f"Ghi chú: {html.escape(str(item.get('note') or '—'))}"
            )
            rows.append([
                Paragraph(detail, normal_style),
                str(item["quantity"]),
                money(item["unit_price"]),
                money(item["line_total"])
            ])

    table = Table(rows, colWidths=[95 * mm, 12 * mm, 30 * mm, 35 * mm], repeatRows=1)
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

    story.extend([table, Spacer(1, 5 * mm)])

    summary = [
        ["Tiền hàng", money(order.get("subtotal", 0))],
        ["Giảm giá", money(order.get("discount_amount", 0))],
        ["Phụ thu", money(order.get("surcharge", 0))],
        ["VAT", money(order.get("vat_amount", 0))],
        ["TỔNG THANH TOÁN", money(order.get("total", 0))],
        ["Khách đưa", money(order.get("received", 0))],
        ["Tiền thừa", money(order.get("change_amount", 0))],
        ["Phương thức", order.get("payment_method", "")]
    ]

    summary_table = Table(summary, colWidths=[120 * mm, 52 * mm])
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
# 9. THANH ĐIỀU HƯỚNG HAI CHẾ ĐỘ
# =========================================================

def switch_to_customer():
    st.session_state.mode = "customer"
    st.session_state.staff_authenticated = False
    st.rerun()


def switch_to_staff():
    st.session_state.mode = "staff"
    st.rerun()


with st.sidebar:
    st.markdown("## ☕ MỘC COFFEE & TEA")
    st.caption("Mộc POS · Hệ thống đặt hàng")

    st.divider()

    if st.session_state.mode == "customer":
        st.markdown("### 🛍️ Chế độ khách hàng")
        st.caption("Xem menu và đặt món trực tuyến")

        if st.button("🔐 Chế độ nhân viên", use_container_width=True):
            st.session_state.mode = "staff_login"
            st.rerun()

    elif st.session_state.mode == "staff_login":
        st.markdown("### 🔐 Đăng nhập nhân viên")
        st.caption("Nhập mã PIN để tiếp tục")

        pin_input = st.text_input(
            "Mã PIN nhân viên",
            type="password",
            key="staff_pin_input"
        )

        if st.button("Đăng nhập", type="primary", use_container_width=True):
            if pin_input == STAFF_PIN:
                st.session_state.staff_authenticated = True
                st.session_state.mode = "staff"
                st.success("Đăng nhập thành công.")
                st.rerun()
            else:
                st.error("Mã PIN không chính xác.")

        if st.button("← Quay lại khách hàng", use_container_width=True):
            switch_to_customer()

    elif st.session_state.mode == "staff":
        st.markdown("### 🔓 Chế độ nhân viên")
        st.caption("Đã xác thực bằng mã PIN")

        staff_page = st.radio(
            "QUẢN LÝ",
            [
                "Bán hàng",
                "Màn hình pha chế",
                "Sản phẩm",
                "Lịch sử hóa đơn",
                "Báo cáo",
                "Cài đặt",
                "Chatbot AI"
            ]
        )

        st.divider()

        if st.button("🛍️ Chuyển sang khách hàng", use_container_width=True):
            switch_to_customer()

        if st.button("Đăng xuất nhân viên", use_container_width=True):
            st.session_state.staff_authenticated = False
            st.session_state.mode = "customer"
            st.rerun()


# =========================================================
# 10. GIAO DIỆN KHÁCH HÀNG
# =========================================================

if st.session_state.mode == "customer":

    st.markdown("""
        <div class="hero">
            <h1>☕ Chào mừng đến với Mộc</h1>
            <p>Thưởng thức hương vị thân quen, đặt món nhanh chóng và tiện lợi.</p>
        </div>
    """, unsafe_allow_html=True)

    try:
        products = get_products()
        toppings_df = get_toppings()
    except Exception as e:
        st.error(f"Không thể tải thực đơn: {e}")
        st.stop()

    menu_col, cart_col = st.columns([1.5, 1], gap="large")

    with menu_col:
        st.subheader("🍃 Thực đơn Mộc")

        category = st.radio(
            "Danh mục",
            ["Tất cả", "Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"],
            horizontal=True
        )

        keyword = st.text_input(
            "🔎 Tìm món yêu thích",
            placeholder="Nhập tên món..."
        )

        filtered = products.copy()

        if not filtered.empty:
            if category != "Tất cả":
                filtered = filtered[filtered["category"] == category]

            if keyword:
                filtered = filtered[
                    filtered["name"].str.contains(keyword, case=False, na=False)
                ]

        if filtered.empty:
            st.info("Hiện chưa có sản phẩm phù hợp.")

        else:
            product_cols = st.columns(3)

            for index, (_, product) in enumerate(filtered.iterrows()):
                with product_cols[index % 3]:
                    with st.container(border=True):
                        st.image(safe_image(product), use_container_width=True)
                        st.markdown(f"**{product['name']}**")
                        st.caption(product["category"])
                        st.markdown(f"**{money(product['price'])}**")

        st.divider()
        st.subheader("➕ Chọn món")

        if not filtered.empty:
            product_ids = filtered["id"].tolist()

            selected_id = st.selectbox(
                "Chọn sản phẩm muốn đặt",
                product_ids,
                format_func=lambda x: (
                    f"{filtered[filtered.id == x].iloc[0]['name']} - "
                    f"{money(filtered[filtered.id == x].iloc[0]['price'])}"
                ),
                key="customer_selected_product"
            )

            product = filtered[filtered["id"] == selected_id].iloc[0]
            is_drink = product["category"] == "Nước uống"

            st.image(safe_image(product), width=230)
            st.markdown(f"### {product['name']}")
            st.write(f"Giá: **{money(product['price'])}**")

            with st.form("customer_add_form"):
                quantity = st.number_input(
                    "Số lượng",
                    min_value=1,
                    max_value=50,
                    value=1
                )

                if is_drink:
                    c1, c2 = st.columns(2)

                    size = c1.selectbox("Kích cỡ", list(DRINK_SIZES.keys()))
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
                            topping_options[
                                f"{topping['name']} (+{money(topping['price'])})"
                            ] = (topping["name"], int(topping["price"]))

                    selected_toppings = st.multiselect(
                        "Topping",
                        list(topping_options.keys())
                    )

                else:
                    size = "Không áp dụng"
                    sugar = "Không áp dụng"
                    ice = "Không áp dụng"
                    temperature = "Không áp dụng"
                    topping_options = {}
                    selected_toppings = []

                    st.info("Sản phẩm đồ ăn không cần tùy chỉnh size, đường, đá hoặc topping.")

                item_note = st.text_input(
                    "Ghi chú món",
                    placeholder="Ví dụ: ít ngọt, đóng gói riêng..."
                )

                add_customer_item = st.form_submit_button(
                    "＋ THÊM VÀO GIỎ HÀNG",
                    type="primary",
                    use_container_width=True
                )

                if add_customer_item:
                    topping_list = [topping_options[x] for x in selected_toppings]
                    topping_names = [x[0] for x in topping_list]
                    topping_price = sum(x[1] for x in topping_list)
                    size_price = DRINK_SIZES[size] if is_drink else 0

                    unit_price = int(product["price"]) + size_price + topping_price
                    qty = int(quantity)

                    st.session_state.customer_cart.append({
                        "key": uuid.uuid4().hex,
                        "name": product["name"],
                        "category": product["category"],
                        "image_url": product.get("image_url", ""),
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
                    })

                    st.success("Đã thêm món vào giỏ hàng.")
                    st.rerun()

    # -----------------------------------------------------
    # GIỎ HÀNG VÀ GỬI ĐƠN
    # -----------------------------------------------------

    with cart_col:
        st.subheader("🛒 Giỏ hàng của bạn")

        cart = st.session_state.customer_cart

        if not cart:
            st.info("Bạn chưa chọn món nào.")

        else:
            for index, item in enumerate(cart):
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])

                    c1.markdown(f"**{index + 1}. {item['name']}**")
                    c1.caption(f"{item['category']} · {item['quantity']} phần")

                    if item["category"] == "Nước uống":
                        c1.caption(
                            f"Size {item['size']} · Đường {item['sugar']} · "
                            f"{item['ice']} · {item['temperature']}"
                        )
                        c1.caption(
                            "Topping: " + (", ".join(item["toppings"]) or "Không")
                        )

                    if item["note"]:
                        c1.caption(f"Ghi chú: {item['note']}")

                    if c2.button("🗑️", key=f"customer_remove_{item['key']}"):
                        st.session_state.customer_cart.pop(index)
                        st.rerun()

                    qcol, pcol = st.columns([1, 2])

                    new_qty = qcol.number_input(
                        "Số lượng",
                        min_value=1,
                        max_value=50,
                        value=int(item["quantity"]),
                        key=f"customer_qty_{item['key']}"
                    )

                    item["quantity"] = int(new_qty)
                    item["line_total"] = item["unit_price"] * item["quantity"]

                    pcol.markdown(f"**{money(item['line_total'])}**")

            if st.button("Xóa toàn bộ giỏ hàng", use_container_width=True):
                st.session_state.customer_cart = []
                st.rerun()

        subtotal = sum(item["line_total"] for item in cart)

        st.divider()

        st.markdown("### Tổng đơn hàng")
        st.markdown(
            f"<div class='metric-card'><div class='metric-label'>TẠM TÍNH</div>"
            f"<div class='metric-value'>{money(subtotal)}</div></div>",
            unsafe_allow_html=True
        )

        st.write("")
        st.markdown("### Thông tin nhận đơn")

        customer_name = st.text_input("Tên khách hàng", key="customer_name")
        customer_phone = st.text_input("Số điện thoại", key="customer_phone")
        customer_note = st.text_area(
            "Ghi chú đơn hàng",
            key="customer_order_note",
            placeholder="Ví dụ: ít đá, giao tại quầy..."
        )

        st.caption("Bạn sẽ thanh toán tại quầy khi nhận món.")

        if st.button(
            "✓ GỬI ĐƠN ĐẾN MỘC",
            type="primary",
            use_container_width=True
        ):
            if not cart:
                st.error("Bạn chưa chọn sản phẩm.")
            elif not customer_name.strip():
                st.error("Vui lòng nhập tên khách hàng.")
            elif not customer_phone.strip():
                st.error("Vui lòng nhập số điện thoại.")
            else:
                try:
                    order_id = save_customer_order(
                        cart,
                        customer_name.strip(),
                        customer_phone.strip(),
                        customer_note.strip()
                    )

                    order = get_order(order_id)

                    st.session_state.customer_cart = []
                    st.session_state.customer_last_order = (
                        order.get("invoice_code") if order else str(order_id)
                    )

                    st.success(
                        f"Đặt hàng thành công! Mã đơn: "
                        f"{st.session_state.customer_last_order}"
                    )
                    st.info("Nhân viên Mộc đã nhận được đơn. Vui lòng chờ xác nhận.")
                    st.rerun()

                except Exception as e:
                    st.error(f"Không thể gửi đơn hàng: {e}")

    if st.session_state.get("customer_last_order"):
        st.divider()
        st.success(
            f"Đơn hàng gần nhất của bạn: {st.session_state.customer_last_order}"
        )


# =========================================================
# 11. CHẶN TRUY CẬP KHU VỰC NHÂN VIÊN
# =========================================================

elif st.session_state.mode == "staff_login":
    st.markdown("""
    <div class="hero">
        <h1>🔐 Đăng nhập nhân viên</h1>
        <p>Khu vực dành riêng cho nhân viên Mộc.</p>
    </div>
    """, unsafe_allow_html=True)

    st.info("Vui lòng nhập mã PIN tại thanh bên trái để truy cập hệ thống quản lý.")


elif st.session_state.mode == "staff" and not st.session_state.staff_authenticated:
    st.session_state.mode = "customer"
    st.rerun()


# =========================================================
# 12. GIAO DIỆN NHÂN VIÊN
# =========================================================

elif st.session_state.mode == "staff" and st.session_state.staff_authenticated:

    page = staff_page

    # -----------------------------------------------------
    # BÁN HÀNG TẠI QUẦY
    # -----------------------------------------------------

    if page == "Bán hàng":

        st.markdown("""
        <div class="hero">
            <h1>Quản lý bán hàng</h1>
            <p>Giao diện thu ngân dành cho nhân viên Mộc.</p>
        </div>
        """, unsafe_allow_html=True)

        try:
            products = get_products()
            toppings_df = get_toppings()
        except Exception as e:
            st.error(f"Không thể tải dữ liệu: {e}")
            st.stop()

        menu_col, cart_col = st.columns([1.1, 1], gap="large")

        with menu_col:
            st.subheader("🍽️ Thực đơn")

            group = st.radio(
                "Nhóm sản phẩm",
                ["Tất cả", "Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"],
                horizontal=True
            )

            search = st.text_input("Tìm kiếm món", placeholder="Nhập tên sản phẩm...")
            filtered = products.copy()

            if not filtered.empty:
                if group != "Tất cả":
                    filtered = filtered[filtered["category"] == group]
                if search:
                    filtered = filtered[
                        filtered["name"].str.contains(search, case=False, na=False)
                    ]

            if filtered.empty:
                st.info("Không có sản phẩm.")
            else:
                cols = st.columns(3)
                for index, (_, product) in enumerate(filtered.iterrows()):
                    with cols[index % 3]:
                        with st.container(border=True):
                            st.image(safe_image(product), use_container_width=True)
                            st.markdown(f"**{product['name']}**")
                            st.caption(money(product["price"]))

                selected_id = st.selectbox(
                    "Chọn sản phẩm",
                    filtered["id"].tolist(),
                    format_func=lambda x: (
                        f"{filtered[filtered.id == x].iloc[0]['name']} · "
                        f"{money(filtered[filtered.id == x].iloc[0]['price'])}"
                    )
                )

                product = filtered[filtered["id"] == selected_id].iloc[0]
                is_drink = product["category"] == "Nước uống"

                with st.form("staff_add_item"):
                    quantity = st.number_input("Số lượng", min_value=1, max_value=99, value=1)

                    if is_drink:
                        c1, c2 = st.columns(2)
                        size = c1.selectbox("Size", list(DRINK_SIZES.keys()))
                        sugar = c2.selectbox("Đường", ["0%", "25%", "50%", "75%", "100%"], index=2)
                        ice = st.selectbox("Đá", ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"])
                        temperature = st.radio("Nhiệt độ", ["Lạnh", "Nóng"], horizontal=True)

                        topping_options = {}
                        if not toppings_df.empty:
                            for _, topping in toppings_df.iterrows():
                                topping_options[
                                    f"{topping['name']} (+{money(topping['price'])})"
                                ] = (topping["name"], int(topping["price"]))

                        selected_toppings = st.multiselect("Topping", list(topping_options.keys()))
                    else:
                        size = "Không áp dụng"
                        sugar = "Không áp dụng"
                        ice = "Không áp dụng"
                        temperature = "Không áp dụng"
                        topping_options = {}
                        selected_toppings = []
                        st.info("Sản phẩm đồ ăn không có tùy chỉnh đồ uống.")

                    item_note = st.text_input("Ghi chú món")
                    add = st.form_submit_button("＋ Thêm vào giỏ hàng", type="primary")

                    if add:
                        topping_list = [topping_options[x] for x in selected_toppings]
                        topping_names = [x[0] for x in topping_list]
                        topping_price = sum(x[1] for x in topping_list)
                        size_price = DRINK_SIZES[size] if is_drink else 0
                        unit_price = int(product["price"]) + size_price + topping_price
                        qty = int(quantity)

                        st.session_state.cart.append({
                            "key": uuid.uuid4().hex,
                            "name": product["name"],
                            "category": product["category"],
                            "image_url": product.get("image_url", ""),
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
                        })
                        st.success("Đã thêm vào giỏ.")
                        st.rerun()

        with cart_col:
            st.subheader("🛒 Giỏ hàng tại quầy")

            for index, item in enumerate(st.session_state.cart):
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    c1.markdown(f"**{item['name']}**")
                    c1.caption(f"{item['category']} · {money(item['unit_price'])}")

                    if c2.button("🗑️", key=f"staff_remove_{item['key']}"):
                        st.session_state.cart.pop(index)
                        st.rerun()

                    qty = st.number_input(
                        "Số lượng",
                        min_value=1,
                        max_value=99,
                        value=int(item["quantity"]),
                        key=f"staff_qty_{item['key']}"
                    )

                    item["quantity"] = int(qty)
                    item["line_total"] = item["unit_price"] * item["quantity"]
                    st.markdown(f"**Thành tiền: {money(item['line_total'])}**")

            if st.button("Xóa giỏ hàng", use_container_width=True):
                st.session_state.cart = []
                st.rerun()

            subtotal = sum(item["line_total"] for item in st.session_state.cart)

            st.divider()
            st.subheader("Thanh toán")

            discount_type = st.selectbox("Giảm giá", ["Không giảm", "Phần trăm", "Số tiền"])
            discount_value = 0

            if discount_type == "Phần trăm":
                discount_value = st.number_input("Giảm (%)", min_value=0.0, max_value=100.0, value=0.0)
            elif discount_type == "Số tiền":
                discount_value = st.number_input("Giảm (VND)", min_value=0, value=0, step=5000)

            surcharge = st.number_input("Phụ thu", min_value=0, value=0, step=1000)
            vat_enabled = st.checkbox("Áp dụng VAT")
            vat_percent = st.number_input("VAT (%)", min_value=0.0, max_value=100.0, value=8.0) if vat_enabled else 0.0

            totals = calculate_total(
                subtotal, discount_type, discount_value, surcharge, vat_percent
            )

            st.markdown(
                f"<div class='metric-card'><div class='metric-label'>TỔNG THANH TOÁN</div>"
                f"<div class='metric-value'>{money(totals['total'])}</div></div>",
                unsafe_allow_html=True
            )

            customer_name = st.text_input("Khách hàng", key="staff_customer_name")
            customer_phone = st.text_input("Số điện thoại", key="staff_customer_phone")
            staff_name = st.text_input("Nhân viên", value="Thu ngân", key="staff_name")
            order_note = st.text_area("Ghi chú đơn hàng", key="staff_order_note")
            payment_method = st.selectbox("Thanh toán", PAYMENT_METHODS)
            received = st.number_input("Khách đưa", min_value=0, value=int(totals["total"]), step=1000)

            st.caption(f"Tiền thừa: **{money(max(0, received - totals['total']))}**")

            if st.button("✓ XÁC NHẬN THANH TOÁN", type="primary", use_container_width=True):
                if not st.session_state.cart:
                    st.error("Giỏ hàng đang trống.")
                elif received < totals["total"]:
                    st.error("Số tiền khách đưa chưa đủ.")
                else:
                    try:
                        order_id = save_order(
                            st.session_state.cart,
                            customer_name,
                            customer_phone,
                            staff_name,
                            order_note,
                            totals,
                            discount_type,
                            discount_value,
                            vat_percent,
                            int(received),
                            payment_method,
                            "Hoàn thành"
                        )
                        st.session_state.last_order_id = order_id
                        st.session_state.cart = []
                        st.success("Thanh toán thành công.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Không thể lưu hóa đơn: {e}")

        if st.session_state.last_order_id:
            order = get_order(st.session_state.last_order_id)
            if order:
                st.divider()
                st.subheader("Hóa đơn vừa tạo")
                st.success(f"{order['invoice_code']} · {money(order['total'])}")
                items = get_order_items(order["id"])
                st.download_button(
                    "⬇ Tải hóa đơn PDF",
                    data=create_pdf(order, items),
                    file_name=f"{order['invoice_code']}.pdf",
                    mime="application/pdf"
                )

    # -----------------------------------------------------
    # MÀN HÌNH PHA CHẾ
    # -----------------------------------------------------

    elif page == "Màn hình pha chế":

        st.markdown("""
        <div class="hero">
            <h1>🍹 Màn hình pha chế</h1>
            <p>Theo dõi và xử lý các đơn hàng khách gửi đến Mộc.</p>
        </div>
        """, unsafe_allow_html=True)

        st.caption("Tải lại trang để cập nhật các đơn hàng mới.")

        if st.button("↻ Làm mới đơn hàng"):
            st.rerun()

        try:
            orders = get_orders()
        except Exception as e:
            st.error(f"Không thể tải đơn hàng: {e}")
            orders = pd.DataFrame()

        if orders.empty:
            st.info("Chưa có đơn hàng.")
        else:
            if "order_status" not in orders.columns:
                st.error("Bảng orders chưa có cột order_status. Vui lòng cập nhật SQL Supabase ở cuối hướng dẫn.")
            else:
                active_orders = orders[
                    orders["order_status"].isin(["Mới", "Đang pha chế"])
                ]

                if active_orders.empty:
                    st.success("Hiện không có đơn cần pha chế.")
                else:
                    for _, order in active_orders.iterrows():
                        with st.container(border=True):
                            st.markdown(f"### 🧾 {order['invoice_code']}")
                            st.markdown(f"**Khách hàng:** {order.get('customer_name') or 'Khách lẻ'}")
                            st.markdown(f"**Số điện thoại:** {order.get('customer_phone') or '—'}")
                            st.markdown(f"**Thời gian:** {order.get('created_at')}")
                            st.markdown(f"**Tổng tiền:** {money(order.get('total', 0))}")
                            st.markdown(f"**Ghi chú:** {order.get('note') or 'Không có'}")

                            items = get_order_items(order["id"])

                            if not items.empty:
                                for _, item in items.iterrows():
                                    st.markdown(
                                        f"- **{item['product_name']}** × {item['quantity']} "
                                        f"({item.get('size') or 'Không áp dụng'})"
                                    )
                                    if item.get("toppings"):
                                        st.caption(f"Topping: {item['toppings']}")
                                    if item.get("note"):
                                        st.caption(f"Ghi chú món: {item['note']}")

                            current_status = order.get("order_status", "Mới")
                            status_index = ORDER_STATUSES.index(current_status) if current_status in ORDER_STATUSES else 0

                            new_status = st.selectbox(
                                "Trạng thái đơn",
                                ORDER_STATUSES,
                                index=status_index,
                                key=f"status_{order['id']}"
                            )

                            if st.button("Cập nhật trạng thái", key=f"update_status_{order['id']}"):
                                try:
                                    supabase.table("orders").update({
                                        "order_status": new_status
                                    }).eq("id", order["id"]).execute()
                                    st.success("Đã cập nhật trạng thái.")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Không thể cập nhật: {e}")

    # -----------------------------------------------------
    # QUẢN LÝ SẢN PHẨM VÀ TOPPING
    # -----------------------------------------------------

    elif page == "Sản phẩm":

        st.markdown("""
        <div class="hero">
            <h1>Quản lý sản phẩm</h1>
            <p>Quản lý thực đơn, giá bán và topping.</p>
        </div>
        """, unsafe_allow_html=True)

        tab1, tab2 = st.tabs(["Sản phẩm", "Topping"])

        with tab1:
            all_products = get_products(active_only=False)

            if not all_products.empty:
                st.dataframe(
                    all_products,
                    use_container_width=True,
                    hide_index=True
                )

            with st.expander("＋ Thêm sản phẩm"):
                with st.form("new_product"):
                    name = st.text_input("Tên sản phẩm")
                    category = st.selectbox("Danh mục", CATEGORIES)
                    price = st.number_input("Giá bán", min_value=0, value=30000, step=1000)
                    image_url = st.text_input("Đường dẫn ảnh")
                    add = st.form_submit_button("Thêm sản phẩm")

                    if add:
                        if not name.strip():
                            st.error("Vui lòng nhập tên.")
                        else:
                            try:
                                supabase.table("products").insert({
                                    "name": name.strip(),
                                    "category": category,
                                    "price": int(price),
                                    "active": 1,
                                    "image_url": image_url.strip() or CATEGORY_IMAGE_URLS.get(category, "")
                                }).execute()
                                st.success("Đã thêm sản phẩm.")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Lỗi: {e}")

            with st.expander("Sửa hoặc xóa sản phẩm"):
                if not all_products.empty:
                    pid = st.selectbox(
                        "Chọn sản phẩm",
                        all_products["id"].tolist(),
                        format_func=lambda x: all_products[all_products.id == x].iloc[0]["name"]
                    )

                    product = all_products[all_products.id == pid].iloc[0]

                    with st.form("edit_product"):
                        new_name = st.text_input("Tên", value=product["name"])
                        new_category = st.selectbox(
                            "Danh mục",
                            CATEGORIES,
                            index=CATEGORIES.index(product["category"]) if product["category"] in CATEGORIES else 0
                        )
                        new_price = st.number_input("Giá", min_value=0, value=int(product["price"]), step=1000)
                        active = st.checkbox("Đang kinh doanh", value=bool(product["active"]))
                        new_image = st.text_input("Ảnh", value=product.get("image_url") or "")
                        save = st.form_submit_button("Lưu thay đổi")

                        if save:
                            try:
                                supabase.table("products").update({
                                    "name": new_name.strip(),
                                    "category": new_category,
                                    "price": int(new_price),
                                    "active": 1 if active else 0,
                                    "image_url": new_image.strip()
                                }).eq("id", int(pid)).execute()
                                st.success("Đã cập nhật.")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Lỗi: {e}")

                    if st.button("Xóa sản phẩm", key="delete_product"):
                        try:
                            supabase.table("products").delete().eq("id", int(pid)).execute()
                            st.success("Đã xóa.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Lỗi xóa: {e}")

        with tab2:
            all_toppings = get_toppings(active_only=False)
            st.dataframe(all_toppings, use_container_width=True, hide_index=True)

            with st.expander("＋ Thêm topping"):
                with st.form("new_topping"):
                    topping_name = st.text_input("Tên topping")
                    topping_price = st.number_input("Giá topping", min_value=0, value=7000, step=1000)
                    add_topping = st.form_submit_button("Thêm topping")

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
                                st.success("Đã thêm topping.")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Lỗi: {e}")

            with st.expander("Sửa hoặc xóa topping"):
                if not all_toppings.empty:
                    tid = st.selectbox(
                        "Chọn topping",
                        all_toppings["id"].tolist(),
                        format_func=lambda x: all_toppings[all_toppings.id == x].iloc[0]["name"]
                    )

                    topping = all_toppings[all_toppings.id == tid].iloc[0]

                    with st.form("edit_topping"):
                        new_name = st.text_input("Tên topping", value=topping["name"])
                        new_price = st.number_input("Giá", min_value=0, value=int(topping["price"]), step=1000)
                        active = st.checkbox("Đang bán", value=bool(topping["active"]))
                        save = st.form_submit_button("Lưu topping")

                        if save:
                            try:
                                supabase.table("toppings").update({
                                    "name": new_name.strip(),
                                    "price": int(new_price),
                                    "active": 1 if active else 0
                                }).eq("id", int(tid)).execute()
                                st.success("Đã cập nhật topping.")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Lỗi: {e}")

                    if st.button("Xóa topping", key="delete_topping"):
                        try:
                            supabase.table("toppings").delete().eq("id", int(tid)).execute()
                            st.success("Đã xóa topping.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Lỗi: {e}")

    # -----------------------------------------------------
    # LỊCH SỬ HÓA ĐƠN
    # -----------------------------------------------------

    elif page == "Lịch sử hóa đơn":

        st.markdown("""
        <div class="hero">
            <h1>Lịch sử hóa đơn</h1>
            <p>Tra cứu và xuất lại hóa đơn.</p>
        </div>
        """, unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        start_date = c1.date_input("Từ ngày", value=date.today() - timedelta(days=30))
        end_date = c2.date_input("Đến ngày", value=date.today())
        keyword = st.text_input("Tìm mã hóa đơn")

        try:
            orders = get_orders()
        except Exception as e:
            st.error(f"Không thể tải dữ liệu: {e}")
            orders = pd.DataFrame()

        if not orders.empty:
            orders["_date"] = pd.to_datetime(orders["created_at"], errors="coerce").dt.date
            orders = orders[
                (orders["_date"] >= start_date) &
                (orders["_date"] <= end_date)
            ]

            if keyword:
                orders = orders[
                    orders["invoice_code"].str.contains(keyword, case=False, na=False)
                ]

        if orders.empty:
            st.info("Không tìm thấy hóa đơn.")
        else:
            display_columns = [
                col for col in [
                    "invoice_code", "created_at", "customer_name",
                    "total", "payment_method", "order_status"
                ] if col in orders.columns
            ]

            st.dataframe(
                orders[display_columns],
                use_container_width=True,
                hide_index=True
            )

            selected_code = st.selectbox("Chọn hóa đơn", orders["invoice_code"].tolist())
            selected_order = orders[orders["invoice_code"] == selected_code].iloc[0].to_dict()

            items = get_order_items(selected_order["id"])
            st.subheader(f"Hóa đơn {selected_code}")
            st.write(f"Khách hàng: {selected_order.get('customer_name') or 'Khách lẻ'}")
            st.write(f"Tổng thanh toán: **{money(selected_order['total'])}**")
            st.dataframe(items, use_container_width=True, hide_index=True)

            st.download_button(
                "⬇ Tải hóa đơn PDF",
                data=create_pdf(selected_order, items),
                file_name=f"{selected_code}.pdf",
                mime="application/pdf"
            )

    # -----------------------------------------------------
    # BÁO CÁO DOANH THU
    # -----------------------------------------------------

    elif page == "Báo cáo":

        st.markdown("""
        <div class="hero">
            <h1>Báo cáo doanh thu</h1>
            <p>Theo dõi doanh thu và tình hình kinh doanh.</p>
        </div>
        """, unsafe_allow_html=True)

        period = st.selectbox(
            "Khoảng thời gian",
            ["Hôm nay", "7 ngày gần nhất", "Tháng này", "Tất cả"]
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

        try:
            report = get_orders()
        except Exception as e:
            st.error(f"Không thể tải báo cáo: {e}")
            report = pd.DataFrame()

        if not report.empty:
            report["_date"] = pd.to_datetime(report["created_at"], errors="coerce").dt.date
            report = report[
                (report["_date"] >= start) &
                (report.get("order_status", pd.Series(["Hoàn thành"] * len(report), index=report.index)) != "Đã hủy")
            ]

        if report.empty:
            st.info("Chưa có dữ liệu.")
        else:
            revenue = int(report["total"].sum())
            count = len(report)
            average = int(revenue / count) if count else 0

            c1, c2, c3 = st.columns(3)
            c1.metric("Doanh thu", money(revenue))
            c2.metric("Số đơn", count)
            c3.metric("Trung bình / đơn", money(average))

            report["Ngày"] = pd.to_datetime(report["created_at"], errors="coerce").dt.date.astype(str)
            daily = report.groupby("Ngày", as_index=False)["total"].sum()
            daily.columns = ["Ngày", "Doanh thu"]

            st.subheader("Doanh thu theo ngày")
            st.bar_chart(daily.set_index("Ngày"))

            st.subheader("Phương thức thanh toán")
            if "payment_method" in report.columns:
                payment = report.groupby("payment_method", as_index=False)["total"].sum()
                payment.columns = ["Phương thức", "Doanh thu"]
                st.dataframe(payment, use_container_width=True, hide_index=True)

            st.subheader("Danh sách giao dịch")
            st.dataframe(report, use_container_width=True, hide_index=True)

    # -----------------------------------------------------
    # CÀI ĐẶT CỬA HÀNG
    # -----------------------------------------------------

    elif page == "Cài đặt":

        st.markdown("""
        <div class="hero">
            <h1>Cài đặt cửa hàng</h1>
            <p>Thông tin hiển thị trên hóa đơn.</p>
        </div>
        """, unsafe_allow_html=True)

        with st.form("shop_settings"):
            shop_name = st.text_input(
                "Tên quán",
                value=get_setting("shop_name", "MỘC COFFEE & TEA")
            )
            shop_address = st.text_input(
                "Địa chỉ",
                value=get_setting("shop_address", "")
            )
            shop_phone = st.text_input(
                "Số điện thoại",
                value=get_setting("shop_phone", "")
            )

            save = st.form_submit_button("Lưu thông tin", type="primary")

            if save:
                try:
                    save_setting("shop_name", shop_name.strip())
                    save_setting("shop_address", shop_address.strip())
                    save_setting("shop_phone", shop_phone.strip())
                    st.success("Đã lưu thông tin cửa hàng.")
                except Exception as e:
                    st.error(f"Không thể lưu: {e}")

    # -----------------------------------------------------
    # CHATBOT AI
    # -----------------------------------------------------

    elif page == "Chatbot AI":

        st.markdown("""
        <div class="hero">
            <h1>Trợ lý AI Mộc POS</h1>
            <p>Tư vấn menu, chăm sóc khách hàng, marketing và vận hành.</p>
        </div>
        """, unsafe_allow_html=True)

        api_key = get_secret("GEMINI_API_KEY")

        if not api_key:
            st.warning("Chưa cấu hình GEMINI_API_KEY trong Streamlit Secrets.")

        if st.button("Xóa hội thoại"):
            st.session_state.gemini_chat_history = []
            st.rerun()

        try:
            menu_df = get_products(active_only=True)
            if not menu_df.empty:
                menu_context = "\n".join(
                    f"- {row['name']} | {row['category']} | {int(row['price']):,} VND"
                    for _, row in menu_df.iterrows()
                )
            else:
                menu_context = "Chưa có sản phẩm."
        except Exception:
            menu_context = "Không đọc được menu."

        system_instruction = f"""
Bạn là Mộc AI, trợ lý cho quán cà phê và trà sữa Mộc.

Hãy trả lời bằng tiếng Việt, thân thiện, rõ ràng và thực tế.

Bạn có thể:
- Tư vấn món theo khẩu vị.
- Gợi ý combo.
- Viết nội dung quảng cáo.
- Đề xuất chương trình marketing.
- Hỗ trợ chăm sóc khách hàng.
- Tư vấn vận hành quán.

Không tự bịa giá, sản phẩm hoặc số liệu.
Không tự thực hiện thanh toán hay sửa dữ liệu POS.

MENU HIỆN TẠI:
{menu_context}
"""

        for message in st.session_state.gemini_chat_history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        prompt = st.chat_input("Nhập câu hỏi cho Mộc AI...")

        if prompt:
            st.session_state.gemini_chat_history.append({
                "role": "user",
                "content": prompt
            })

            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                if not api_key:
                    answer = "Bạn chưa cấu hình GEMINI_API_KEY trong Streamlit Secrets."
                    st.warning(answer)
                else:
                    try:
                        client = genai.Client(api_key=api_key)

                        contents = []
                        for message in st.session_state.gemini_chat_history[-20:]:
                            contents.append({
                                "role": "user" if message["role"] == "user" else "model",
                                "parts": [{"text": message["content"]}]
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

                        answer = response.text or "Mình chưa tạo được câu trả lời."
                        st.markdown(answer)

                    except Exception as e:
                        answer = f"Không thể kết nối Gemini: {e}"
                        st.error(answer)

            st.session_state.gemini_chat_history.append({
                "role": "assistant",
                "content": answer
            })


# =========================================================
# 13. CHÂN TRANG
# =========================================================

st.sidebar.divider()
st.sidebar.caption("MỘC POS · COFFEE & TEA")
