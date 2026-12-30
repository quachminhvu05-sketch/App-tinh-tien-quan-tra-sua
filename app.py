# -*- coding: utf-8 -*-
"""
MỘC POS - Quản lý bán hàng
Stack: Streamlit + Supabase + Gemini
Cài đặt:
  pip install streamlit supabase pandas google-genai reportlab
Chạy:
  streamlit run app.py

Streamlit Secrets:
SUPABASE_URL = "https://xxxx.supabase.co"
SUPABASE_KEY = "your-supabase-key"
STAFF_PIN = "your-pin"
GEMINI_API_KEY = "your-gemini-key"
"""

import os
import uuid
import html
from io import BytesIO
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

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
    page_title="Mộc POS - Quản lý bán hàng",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")
GEMINI_MODEL = "gemini-2.5-flash"

CATEGORIES = ["Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"]
DRINK_SIZES = {"S": 0, "M": 5000, "L": 10000}
PAYMENT_METHODS = ["Tiền mặt", "Chuyển khoản", "Thẻ", "Khác"]
ORDER_STATUSES = ["Mới", "Đang pha chế", "Hoàn tất", "Đã hủy"]

PRODUCT_IMAGE_URLS = {
    "Trà sữa truyền thống": "https://images.unsplash.com/photo-1676693420436-7fa448f054eb?auto=format&fit=crop&w=900&q=85",
    "Trà sữa matcha": "https://qitea.fi/assets/img/main/matcha.jpg",
    "Trà đào cam sả": "https://catalogue.bikanervala.com/cdn/shop/files/PeachIceTea.jpg?v=1776850460&width=1020",
    "Trà vải": "https://images.unsplash.com/photo-1758705206938-a196ac3ae3bb?auto=format&fit=crop&w=900&q=85",
    "Bạc xỉu": "https://chaosuonbebu.com/cdn/shop/files/cafe-sua-tuoi-bac-siu_2.jpg?v=1738581102",
    "Cà phê sữa": "https://images.unsplash.com/photo-1461023058943-07fcbe16d735?auto=format&fit=crop&w=900&q=85",
    "Matcha đá xay": "https://img.postershop.me/cdn-cgi/image/width%3D1024%2Cformat%3Dwebp/https%3A/img.postershop.me/5168/65a765f7-82dd-4eaf-bf5c-6c510b7354ef_image.jpeg",
    "Chocolate đá xay": "https://tb-static.uber.com/prod/image-proc/processed_images/b48549ede43b17fb82c8621555e39649/58f691da9eaef86b0b51f9b2c483fe63.jpeg",
    "Bánh tiramisu": "https://beyazevgazinosu.com/upload/menu/8/TATLI2-Photoroom.jpg",
    "Croissant bơ": "https://131310657.cdn6.editmysite.com/uploads/1/3/1/3/131310657/IMJLMW4D7Q2GTXF6RCMFWXYX.jpeg",
    "Cheesecake": "https://www.lavanguardia.com/uploads/2023/06/06/647f14707eb62.jpeg",
    "Bánh mousse chocolate": "https://snapcalorie-webflow-website.s3.us-east-2.amazonaws.com/media/food_pics_v2/chocolate_mousse_cake.jpg",
    "Khoai tây chiên": "https://assets.nextorder.co/menu-items/1mhw0ETNljCJDV2uZia4/generated_1770758079800.png",
    "Sandwich gà": "https://d1w7312wesee68.cloudfront.net/a_QoHEnOU-GjtlmawAPumABWuGHnUmc5QVwuP8wVJQo/resize%3Afit%3A720%3A720/plain/s3%3A/toasttab/restaurants/restaurant-89188000000000000/menu/items/2/item-600000000391896522_1663085585.jpg",
    "Gà viên chiên": "https://i.pinimg.com/736x/03/a8/32/03a83294abd7471bb72982adf296160a.jpg",
    "Xúc xích chiên": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85",
}
TOPPING_IMAGE_URL = "https://images.unsplash.com/photo-1558857563-b371033873b8?auto=format&fit=crop&w=500&q=80"
CATEGORY_IMAGE_URLS = {
    "Nước uống": "https://images.unsplash.com/photo-1758705206938-a196ac3ae3bb?auto=format&fit=crop&w=900&q=85",
    "Bánh": "https://images.unsplash.com/photo-1740782440952-cecf53abe574?auto=format&fit=crop&w=900&q=85",
    "Đồ ăn nhẹ": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85",
    "Khác": "https://images.unsplash.com/photo-1658238124280-5b0eb91ebd01?auto=format&fit=crop&w=900&q=85",
}


# =========================================================
# 2. SECRETS, SUPABASE
# =========================================================

def get_secret(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name, default)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, default)


SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Thiếu SUPABASE_URL hoặc SUPABASE_KEY. Hãy cấu hình trong Streamlit Secrets.")
    st.stop()

try:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    supabase.table("products").select("id").limit(1).execute()
except Exception as exc:
    st.error(f"Không thể kết nối Supabase: {exc}")
    st.stop()


# =========================================================
# 3. GIAO DIỆN - MÀU CHỮ VÀ ĐỘ TƯƠNG PHẢN
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');

:root {
    --moc-green: #24483d;
    --moc-green-2: #315b4d;
    --moc-cream: #f7f7f2;
    --moc-text: #20352e;
    --moc-muted: #64736c;
    --moc-border: #dce5df;
}
html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif !important;
}
.stApp { background: var(--moc-cream); color: var(--moc-text); }
[data-testid="stAppViewContainer"] .main .block-container { padding-top: 1.5rem; }
p, li, label, .stMarkdown, [data-testid="stCaptionContainer"] {
    color: var(--moc-text);
}
h1, h2, h3, h4, h5 { color: var(--moc-green) !important; }
section[data-testid="stSidebar"] {
    background: #203b35;
}
section[data-testid="stSidebar"] * {
    color: #ffffff !important;
}
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea,
section[data-testid="stSidebar"] [data-baseweb="select"] input {
    background: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}
section[data-testid="stSidebar"] [data-baseweb="select"] > div {
    background: #ffffff !important;
}
.hero {
    background: linear-gradient(115deg,#203b35,#42665a);
    color: white; padding: 25px; border-radius: 16px; margin-bottom: 20px;
}
.hero h1 { color: white !important; margin: 0; font-size: 27px; }
.hero p { color: #e1ebe5 !important; margin-bottom: 0; }
.metric-card {
    background: white; border: 1px solid var(--moc-border);
    border-radius: 14px; padding: 17px;
}
.metric-label { color: #68736c; font-size: 12px; }
.metric-value { color: #203b35; font-size: 23px; font-weight: 800; }
div[data-testid="stButton"] button,
div[data-testid="stFormSubmitButton"] button {
    border-radius: 10px; font-weight: 600;
}
div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: #315b4d; border-color: #315b4d; color: white !important;
}
.stTextInput input, .stNumberInput input, .stDateInput input,
.stTimeInput input, .stTextArea textarea,
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
    background: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
    caret-color: #173b32 !important;
    opacity: 1 !important;
}
.stTextInput input::placeholder, .stTextArea textarea::placeholder,
[data-baseweb="input"] input::placeholder,
[data-baseweb="textarea"] textarea::placeholder {
    color: #778780 !important;
    -webkit-text-fill-color: #778780 !important;
    opacity: 1 !important;
}
[data-baseweb="select"] > div, [data-baseweb="popover"],
[data-baseweb="menu"], [role="listbox"], [role="option"] {
    background: #ffffff !important;
    color: #173b32 !important;
}
[data-baseweb="select"] input, [data-baseweb="select"] span,
[data-baseweb="select"] div, [role="option"] * {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}
.stTextInput label, .stNumberInput label, .stDateInput label,
.stTextArea label, .stSelectbox label, .stMultiSelect label {
    color: #244b40 !important;
}
[data-testid="stDataFrame"] { background: white; }
div[data-testid="stChatMessage"] { border-radius: 12px; }

/* Khu vực yêu thích: nền sáng, chữ đậm, tương phản rõ */
.favorites-heading {
    display: flex; align-items: center; gap: 12px;
    background: #e5f0e9; border: 1px solid #b8d1c1;
    border-left: 6px solid #24483d; border-radius: 14px;
    padding: 14px 18px; margin: 8px 0 16px 0;
}
.favorites-heading .heart {
    display: flex; align-items: center; justify-content: center;
    width: 42px; height: 42px; flex: 0 0 42px;
    border-radius: 50%; background: #24483d; color: #ffffff;
    font-size: 23px; font-weight: 800;
}
.favorites-heading h3 {
    color: #173b32 !important; margin: 0 !important;
    font-size: 19px !important; font-weight: 800 !important;
}
.favorites-heading p {
    color: #3f5c50 !important; margin: 3px 0 0 0 !important;
    font-size: 13px !important;
}
.favorite-product-name {
    color: #173b32 !important; font-weight: 800;
    font-size: 16px; margin-top: 7px;
}
.favorite-product-price {
    display: inline-block; color: #ffffff !important;
    background: #315b4d; border-radius: 8px;
    padding: 5px 10px; margin-top: 6px;
    font-weight: 800; font-size: 14px;
}
.favorite-empty {
    background: #f0f5f1; border: 1px dashed #9bb9a6;
    border-radius: 12px; padding: 14px 16px;
    color: #315344 !important; font-weight: 500;
}
/* QUY CHUẨN TƯƠNG PHẢN TOÀN ỨNG DỤNG */
:root {
    --moc-action: #24483d;
    --moc-action-hover: #173b32;
    --moc-danger: #b42332;
    --moc-danger-hover: #8f1d29;
    --moc-surface: #ffffff;
    --moc-text-strong: #173b32;
    --moc-text-muted: #52645b;
}
/* Văn bản và nhãn: không dùng màu nhạt trên nền sáng */
.stApp, [data-testid="stAppViewContainer"] .main,
[data-testid="stAppViewContainer"] .main p,
[data-testid="stAppViewContainer"] .main li,
[data-testid="stAppViewContainer"] .main label,
[data-testid="stAppViewContainer"] .main [data-testid="stMarkdownContainer"] {
    color: var(--moc-text-strong) !important;
}
[data-testid="stCaptionContainer"], .stCaption,
[data-testid="stAppViewContainer"] .main small {
    color: var(--moc-text-muted) !important;
    opacity: 1 !important;
}
/* Tất cả nút mặc định: nền sáng, chữ đậm */
div[data-testid="stButton"] button,
div[data-testid="stFormSubmitButton"] button,
div[data-testid="stDownloadButton"] button {
    background: #ffffff !important;
    color: var(--moc-text-strong) !important;
    border: 1px solid #789187 !important;
    opacity: 1 !important;
    font-weight: 700 !important;
    box-shadow: none !important;
}
div[data-testid="stButton"] button p,
div[data-testid="stButton"] button span,
div[data-testid="stFormSubmitButton"] button p,
div[data-testid="stFormSubmitButton"] button span,
div[data-testid="stDownloadButton"] button p,
div[data-testid="stDownloadButton"] button span {
    color: inherit !important;
    -webkit-text-fill-color: currentColor !important;
    opacity: 1 !important;
}
div[data-testid="stButton"] button:hover,
div[data-testid="stFormSubmitButton"] button:hover,
div[data-testid="stDownloadButton"] button:hover {
    border-color: var(--moc-action) !important;
    background: #edf4ef !important;
    color: var(--moc-action-hover) !important;
}
/* Nút chính */
div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: var(--moc-action) !important;
    border-color: var(--moc-action) !important;
    color: #ffffff !important;
}
div[data-testid="stButton"] button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
    background: var(--moc-action-hover) !important;
    color: #ffffff !important;
}
/* Nút xóa: luôn đỏ đậm và chữ trắng, tránh chữ chìm trên nền tối */
.st-key-delete_product button,
.st-key-delete_topping button,
.st-key-customer_remove button,
.st-key-clear_customer_chat button,
.st-key-pos_remove button {
    background: var(--moc-danger) !important;
    border: 1px solid var(--moc-danger) !important;
    color: #ffffff !important;
}
.st-key-delete_product button p, .st-key-delete_product button span,
.st-key-delete_topping button p, .st-key-delete_topping button span,
.st-key-customer_remove button p, .st-key-customer_remove button span,
.st-key-clear_customer_chat button p, .st-key-clear_customer_chat button span,
.st-key-pos_remove button p, .st-key-pos_remove button span {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
/* Ô nhập, chọn và vùng văn bản */
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea,
[data-baseweb="select"] > div, [data-testid="stNumberInput"] button {
    opacity: 1 !important;
}
[data-testid="stAppViewContainer"] .main input,
[data-testid="stAppViewContainer"] .main textarea {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}
/* Bảng, expander, tab và thông báo */
[data-testid="stDataFrame"], [data-testid="stTable"],
[data-testid="stExpander"] {
    color: #173b32 !important;
}
[data-testid="stExpander"] summary,
[data-testid="stTabs"] button {
    color: #173b32 !important;
    font-weight: 600 !important;
}
[data-testid="stAlert"] p { color: #173b32 !important; }
/* Sidebar giữ nền xanh nhưng toàn bộ chữ và nút đủ tương phản */
section[data-testid="stSidebar"] button {
    background: #ffffff !important;
    color: #173b32 !important;
    border: 1px solid #dce5df !important;
}
section[data-testid="stSidebar"] button p,
section[data-testid="stSidebar"] button span {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}
/* Thanh công cụ Streamlit */
[data-testid="stToolbar"] button,
[data-testid="stHeader"] button {
    color: #173b32 !important;
    opacity: 1 !important;
}

/* Nút yêu thích có màu chữ riêng, không phụ thuộc theme Streamlit */
[class*="st-key-customer_fav_"] button {
    border-radius: 10px !important; font-weight: 800 !important;
    min-height: 42px !important;
}
[class*="st-key-customer_fav_"] button[kind="primary"] {
    background: #24483d !important; border: 1px solid #24483d !important;
    color: #ffffff !important;
}
[class*="st-key-customer_fav_"] button[kind="primary"] p,
[class*="st-key-customer_fav_"] button[kind="primary"] span {
    color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
}
[class*="st-key-customer_fav_"] button[kind="secondary"] {
    background: #ffffff !important; border: 1px solid #315b4d !important;
    color: #24483d !important;
}
[class*="st-key-customer_fav_"] button[kind="secondary"] p,
[class*="st-key-customer_fav_"] button[kind="secondary"] span {
    color: #24483d !important; -webkit-text-fill-color: #24483d !important;
}
</style>
""", unsafe_allow_html=True)


# =========================================================
# 4. HÀM DÙNG CHUNG
# =========================================================

def now_local() -> datetime:
    return datetime.now(APP_TIMEZONE)


def money(value) -> str:
    return f"{int(value or 0):,}".replace(",", ".") + " đ"


def safe_image(product) -> str:
    name = str(product.get("name", "")).strip()
    category = product.get("category", "Khác")
    return (
        product.get("image_url")
        or PRODUCT_IMAGE_URLS.get(name)
        or CATEGORY_IMAGE_URLS.get(category, CATEGORY_IMAGE_URLS["Khác"])
    )


def db_rows(response):
    return response.data if getattr(response, "data", None) else []


def get_products(active_only=True) -> pd.DataFrame:
    query = supabase.table("products").select("*")
    if active_only:
        query = query.eq("active", 1)
    return pd.DataFrame(db_rows(query.order("name").execute()))


def get_toppings(active_only=True) -> pd.DataFrame:
    query = supabase.table("toppings").select("*")
    if active_only:
        query = query.eq("active", 1)
    return pd.DataFrame(db_rows(query.order("name").execute()))


def get_setting(key, default=""):
    result = supabase.table("settings").select("setting_value").eq(
        "setting_key", key
    ).limit(1).execute()
    if result.data:
        return result.data[0].get("setting_value", default)
    return default


def save_setting(key, value):
    supabase.table("settings").upsert(
        {"setting_key": key, "setting_value": str(value)},
        on_conflict="setting_key",
    ).execute()


def get_order(order_id):
    result = supabase.table("orders").select("*").eq("id", order_id).limit(1).execute()
    return result.data[0] if result.data else None


def get_order_items(order_id) -> pd.DataFrame:
    result = supabase.table("order_items").select("*").eq("order_id", order_id).execute()
    return pd.DataFrame(db_rows(result))


def calculate_total(subtotal, discount_type, discount_value, surcharge, vat_percent):
    subtotal = max(0, int(subtotal or 0))
    discount_value = max(0, float(discount_value or 0))
    if discount_type == "Phần trăm":
        discount = round(subtotal * min(discount_value, 100) / 100)
    elif discount_type == "Số tiền":
        discount = min(subtotal, int(discount_value))
    else:
        discount = 0
    surcharge = max(0, int(surcharge or 0))
    before_vat = max(0, subtotal - discount + surcharge)
    vat = round(before_vat * min(max(float(vat_percent or 0), 0), 100) / 100)
    return {
        "subtotal": subtotal, "discount": discount, "surcharge": surcharge,
        "vat": vat, "total": before_vat + vat,
    }


# =========================================================
# 5. DỮ LIỆU MẶC ĐỊNH
# =========================================================

def init_data():
    existing_products = db_rows(supabase.table("products").select("id").limit(1).execute())
    if not existing_products:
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
            ("Xúc xích chiên", "Đồ ăn nhẹ", 25000),
        ]
        rows = [{
            "name": name, "category": category, "price": price, "active": 1,
            "image_url": PRODUCT_IMAGE_URLS.get(
                name, CATEGORY_IMAGE_URLS.get(category, "")
            )
        } for name, category, price in samples]
        supabase.table("products").insert(rows).execute()

    existing_toppings = db_rows(supabase.table("toppings").select("id").limit(1).execute())
    if not existing_toppings:
        rows = [
            {"name": "Trân châu đen", "price": 7000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Trân châu trắng", "price": 7000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Thạch trái cây", "price": 6000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Pudding trứng", "price": 8000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Kem cheese", "price": 10000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Shot espresso", "price": 10000, "active": 1, "image_url": TOPPING_IMAGE_URL},
        ]
        supabase.table("toppings").insert(rows).execute()

    defaults = {
        "shop_name": "MỘC COFFEE & TEA",
        "shop_address": "",
