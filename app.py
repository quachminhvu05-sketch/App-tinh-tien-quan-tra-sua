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
GEMINI_MODEL = "gemini-3.5-flash-lite"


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

/* ===== MOC POS - GIAO DIEN TOAN UNG DUNG ===== */

:root {
    --moc-green: #24483d;
    --moc-green-dark: #173b32;
    --moc-cream: #f7f7f2;
    --moc-text: #20352e;
    --moc-muted: #52645b;
    --moc-border: #dce5df;
    --moc-danger: #b42332;
}

html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif !important;
}

.stApp {
    background: var(--moc-cream) !important;
    color: var(--moc-text) !important;
}

[data-testid="stAppViewContainer"] .main .block-container {
    padding-top: 1.5rem;
}

/* CHU - NOI DUNG */
.stApp p,
.stApp li,
.stApp label,
.stApp .stMarkdown,
[data-testid="stCaptionContainer"] {
    color: var(--moc-text) !important;
    opacity: 1 !important;
}

h1, h2, h3, h4, h5 {
    color: var(--moc-green) !important;
}

/* SIDEBAR */
section[data-testid="stSidebar"] {
    background: #203b35 !important;
}

section[data-testid="stSidebar"] * {
    color: #ffffff !important;
}

section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea {
    background: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}

/* O NHAP LIEU */
.stTextInput input,
.stNumberInput input,
.stDateInput input,
.stTimeInput input,
.stTextArea textarea,
[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea {
    background: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
    caret-color: #173b32 !important;
    opacity: 1 !important;
}

input::placeholder,
textarea::placeholder {
    color: #778780 !important;
    -webkit-text-fill-color: #778780 !important;
    opacity: 1 !important;
}

/* DANH SACH LUA CHON */
[data-baseweb="select"] > div,
[data-baseweb="popover"],
[data-baseweb="menu"],
[role="listbox"],
[role="option"] {
    background: #ffffff !important;
    color: #173b32 !important;
}

[data-baseweb="select"] *,
[role="option"] * {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}

/* NUT MAC DINH */
div[data-testid="stButton"] button,
div[data-testid="stFormSubmitButton"] button,
div[data-testid="stDownloadButton"] button {
    background: #ffffff !important;
    color: #173b32 !important;
    border: 1px solid #789187 !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}

div[data-testid="stButton"] button p,
div[data-testid="stButton"] button span {
    color: inherit !important;
    -webkit-text-fill-color: currentColor !important;
}

/* NUT CHINH */
div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: #24483d !important;
    border-color: #24483d !important;
    color: #ffffff !important;
}

div[data-testid="stButton"] button[kind="primary"] *,
div[data-testid="stFormSubmitButton"] button[kind="primary"] * {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}

/* NUT XOA */
.st-key-delete_product button,
.st-key-delete_topping button,
.st-key-customer_remove button,
.st-key-clear_customer_chat button,
.st-key-pos_remove button {
    background: #b42332 !important;
    border-color: #b42332 !important;
    color: #ffffff !important;
}

.st-key-delete_product button *,
.st-key-delete_topping button *,
.st-key-customer_remove button *,
.st-key-clear_customer_chat button *,
.st-key-pos_remove button * {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}

/* KHU VUC YEU THICH */
.favorites-heading {
    background: #e5f0e9;
    border: 1px solid #b8d1c1;
    border-left: 6px solid #24483d;
    border-radius: 14px;
    padding: 14px 18px;
    margin: 8px 0 16px;
}

.favorites-heading .heart {
    background: #24483d;
    color: #ffffff !important;
    border-radius: 50%;
}

.favorites-heading h3 {
    color: #173b32 !important;
    font-weight: 800 !important;
}

.favorites-heading p {
    color: #3f5c50 !important;
}

.favorite-product-name {
    color: #173b32 !important;
    font-weight: 800;
}

.favorite-product-price {
    background: #315b4d;
    color: #ffffff !important;
    border-radius: 8px;
    padding: 5px 10px;
    font-weight: 800;
}

.favorite-empty {
    background: #f0f5f1;
    border: 1px dashed #9bb9a6;
    border-radius: 12px;
    padding: 14px;
    color: #315344 !important;
}

/* NUT YEU THICH */
[class*="st-key-customer_fav_"] button[kind="primary"] {
    background: #24483d !important;
    color: #ffffff !important;
}

[class*="st-key-customer_fav_"] button[kind="secondary"] {
    background: #ffffff !important;
    color: #24483d !important;
    border: 1px solid #315b4d !important;
}

[class*="st-key-customer_fav_"] button * {
    -webkit-text-fill-color: currentColor !important;
}

/* BANG, TAB, THONG BAO */
[data-testid="stDataFrame"],
[data-testid="stTable"],
[data-testid="stExpander"] {
    color: #173b32 !important;
}

[data-testid="stExpander"] summary,
[data-testid="stTabs"] button {
    color: #173b32 !important;
    font-weight: 600 !important;
}

[data-testid="stAlert"] p {
    color: #173b32 !important;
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
}

.hero p {
    color: #e1ebe5 !important;
}

/* THE METRIC */
.metric-card {
    background: white;
    border: 1px solid var(--moc-border);
    border-radius: 14px;
    padding: 17px;
}

.metric-label {
    color: #52645b;
    font-size: 12px;
}

.metric-value {
    color: #203b35;
    font-size: 23px;
    font-weight: 800;
}

/* CHAT */
div[data-testid="stChatMessage"] {
    border-radius: 12px;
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
        "shop_phone": "",
    }
    for key, value in defaults.items():
        if not db_rows(supabase.table("settings").select("setting_key").eq(
            "setting_key", key
        ).limit(1).execute()):
            save_setting(key, value)


try:
    init_data()
except Exception as exc:
    st.error(f"Lỗi khởi tạo dữ liệu: {exc}. Kiểm tra cấu trúc các bảng Supabase.")
    st.stop()


# =========================================================
# 6. SESSION STATE
# =========================================================

DEFAULT_STATE = {
    "cart": [],
    "customer_cart": [],
    "last_order_id": None,
    "staff_authenticated": False,
    "staff_chat_history": [],
    "customer_chat_history": [],
    "customer_favorites": [],
    "customer_profile": {"name": "", "phone": ""},
}
for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value.copy() if isinstance(value, (list, dict)) else value


# =========================================================
# 7. LƯU ĐƠN HÀNG
# =========================================================

def save_order(cart, customer_name, customer_phone, staff, note, totals,
               discount_type, discount_value, vat_percent, received,
               payment_method, order_status="Hoàn tất"):
    if not cart:
        raise ValueError("Giỏ hàng đang trống.")
    if int(received) < int(totals["total"]):
        raise ValueError("Số tiền khách đưa chưa đủ.")

    invoice_code = "POS-" + now_local().strftime("%y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4].upper()
    created_at = now_local().strftime("%Y-%m-%d %H:%M:%S")
    order_data = {
        "invoice_code": invoice_code,
        "created_at": created_at,
        "customer_name": customer_name.strip() if customer_name else "Khách lẻ",
        "customer_phone": customer_phone.strip() if customer_phone else "",
        "staff": staff or "",
        "note": note or "",
        "subtotal": int(totals["subtotal"]),
        "discount_type": discount_type,
        "discount_value": float(discount_value or 0),
        "discount_amount": int(totals["discount"]),
        "surcharge": int(totals["surcharge"]),
        "vat_percent": float(vat_percent or 0),
        "vat_amount": int(totals["vat"]),
        "total": int(totals["total"]),
        "received": int(received),
        "change_amount": int(received) - int(totals["total"]),
        "payment_method": payment_method,
        "order_status": order_status,
    }

    order_result = supabase.table("orders").insert(order_data).execute()
    if not order_result.data:
        raise RuntimeError("Supabase không trả về hóa đơn vừa tạo.")
    order_id = order_result.data[0]["id"]

    item_rows = []
    for item in cart:
        item_rows.append({
            "order_id": order_id,
            "product_name": item["name"],
            "category": item.get("category", ""),
            "size": item.get("size", "Không áp dụng"),
            "size_price": int(item.get("size_price", 0)),
            "toppings": ", ".join(item.get("toppings", [])) or "Không",
            "toppings_price": int(item.get("toppings_price", 0)),
            "sugar": item.get("sugar", "Không áp dụng"),
            "ice": item.get("ice", "Không áp dụng"),
            "temperature": item.get("temperature", "Không áp dụng"),
            "quantity": int(item["quantity"]),
            "unit_price": int(item["unit_price"]),
            "line_total": int(item["unit_price"]) * int(item["quantity"]),
            "note": item.get("note", ""),
        })
    if item_rows:
        try:
            supabase.table("order_items").insert(item_rows).execute()
        except Exception:
            # Tránh để hóa đơn mồ côi nếu insert chi tiết thất bại.
            try:
                supabase.table("orders").delete().eq("id", order_id).execute()
            except Exception:
                pass
            raise
    return order_id


# =========================================================
# 8. PDF HÓA ĐƠN
# =========================================================

def create_pdf(order, items):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=15*mm, leftMargin=15*mm,
        topMargin=15*mm, bottomMargin=15*mm,
    )
    styles = getSampleStyleSheet()
    regular_font, bold_font = "Helvetica", "Helvetica-Bold"

    font_pairs = [
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("/System/Library/Fonts/Supplemental/Arial.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]
    for regular_path, bold_path in font_pairs:
        if os.path.exists(regular_path):
            try:
                pdfmetrics.registerFont(TTFont("MocPOSFont", regular_path))
                regular_font = "MocPOSFont"
                if os.path.exists(bold_path):
                    pdfmetrics.registerFont(TTFont("MocPOSFontBold", bold_path))
                    bold_font = "MocPOSFontBold"
                break
            except Exception:
                continue

    title = ParagraphStyle(
        "MocTitle", parent=styles["Title"], fontName=bold_font,
        fontSize=17, alignment=1, textColor=colors.HexColor("#203b35"),
    )
    normal = ParagraphStyle(
        "MocNormal", parent=styles["Normal"], fontName=regular_font,
        fontSize=8.5, leading=12,
    )
    center = ParagraphStyle("MocCenter", parent=normal, alignment=1)

    shop_name = html.escape(get_setting("shop_name", "MỘC COFFEE & TEA"))
    address = html.escape(get_setting("shop_address", ""))
    phone = html.escape(get_setting("shop_phone", ""))
    story = [
        Paragraph(shop_name, title),
        Paragraph(address or " ", center),
        Paragraph(f"Điện thoại: {phone}" if phone else " ", center),
        Spacer(1, 7*mm),
        Paragraph("HÓA ĐƠN THANH TOÁN", title),
        Spacer(1, 4*mm),
        Paragraph(f"Mã hóa đơn: {html.escape(str(order.get('invoice_code', '')))}", normal),
        Paragraph(f"Thời gian: {html.escape(str(order.get('created_at', '')))}", normal),
        Paragraph(f"Khách hàng: {html.escape(str(order.get('customer_name') or 'Khách lẻ'))}", normal),
        Paragraph(f"Nhân viên: {html.escape(str(order.get('staff') or '—'))}", normal),
        Paragraph(f"Trạng thái: {html.escape(str(order.get('order_status') or 'Hoàn tất'))}", normal),
        Spacer(1, 4*mm),
    ]

    rows = [["Tên món / tùy chọn", "SL", "Đơn giá", "Thành tiền"]]
    if not items.empty:
        for _, item in items.iterrows():
            detail = (
                f"<b>{html.escape(str(item.get('product_name', '')))}</b><br/>"
                f"Size: {html.escape(str(item.get('size') or 'Không áp dụng'))}<br/>"
                f"Topping: {html.escape(str(item.get('toppings') or 'Không'))}<br/>"
                f"Ghi chú: {html.escape(str(item.get('note') or '—'))}"
            )
            rows.append([
                Paragraph(detail, normal), str(item.get("quantity", 0)),
                money(item.get("unit_price", 0)), money(item.get("line_total", 0)),
            ])

    table = Table(rows, colWidths=[94*mm, 12*mm, 30*mm, 36*mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eee9")),
        ("FONTNAME", (0, 0), (-1, -1), regular_font),
        ("FONTNAME", (0, 0), (-1, 0), bold_font),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([table, Spacer(1, 5*mm)])

    summary = [
        ["Tiền hàng", money(order.get("subtotal", 0))],
        ["Giảm giá", money(order.get("discount_amount", 0))],
        ["Phụ thu", money(order.get("surcharge", 0))],
        ["VAT", money(order.get("vat_amount", 0))],
        ["TỔNG THANH TOÁN", money(order.get("total", 0))],
        ["Khách đưa", money(order.get("received", 0))],
        ["Tiền thừa", money(order.get("change_amount", 0))],
        ["Phương thức", str(order.get("payment_method", ""))],
    ]
    summary_table = Table(summary, colWidths=[120*mm, 52*mm])
    summary_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), regular_font),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEABOVE", (0, 4), (-1, 4), 1, colors.HexColor("#203b35")),
        ("FONTNAME", (0, 4), (-1, 4), bold_font),
    ]))
    story.extend([summary_table, Spacer(1, 7*mm),
                  Paragraph("Cảm ơn quý khách và hẹn gặp lại!", center)])
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


# =========================================================
# 9. CHATBOT GEMINI DÙNG CHUNG
# =========================================================

def build_menu_context() -> str:
    try:
        products = get_products(active_only=True)
        if products.empty:
            return "Hiện chưa có món nào đang bán."
        lines = []
        for _, row in products.iterrows():
            lines.append(
                f"- {row['name']} | Danh mục: {row['category']} | "
                f"Giá: {money(row['price'])}"
            )
        return "\n".join(lines)
    except Exception:
        return "Hiện không tải được menu từ hệ thống."


def ask_gemini(prompt: str, history: list, audience: str) -> str:
    api_key = get_secret("GEMINI_API_KEY")
    if not api_key:
        return "Chatbot chưa được cấu hình GEMINI_API_KEY. Vui lòng liên hệ quản trị viên."

    menu_context = build_menu_context()
    if audience == "customer":
        system_instruction = f"""
Bạn là Mộc AI, nhân viên tư vấn thân thiện của quán Mộc Coffee & Tea.
Trả lời bằng tiếng Việt, ngắn gọn, lịch sự, dễ hiểu.
Bạn tư vấn menu, khẩu vị, đồ uống, bánh, topping và combo.
Chỉ sử dụng tên món và giá có trong MENU hiện tại. Không tự bịa nguyên liệu,
thành phần gây dị ứng, lượng caffeine hoặc thông tin sức khỏe. Nếu không rõ,
hãy nói khách có thể hỏi nhân viên tại quầy.
Không nhận đơn, không xác nhận thanh toán, không tự thay đổi dữ liệu POS.
Khi gợi ý món, nêu giá nếu giá có trong menu.

MENU HIỆN TẠI:
{menu_context}
"""
    else:
        system_instruction = f"""
Bạn là Mộc AI, trợ lý vận hành cho nhân viên cửa hàng Mộc.
Trả lời tiếng Việt, thực tế, có cấu trúc. Hỗ trợ bán hàng, chăm sóc khách,
marketing, combo, quy trình vận hành và phân tích menu.
Không tự bịa số liệu doanh thu hoặc tồn kho. Không tuyên bố đã sửa dữ liệu POS.
MENU HIỆN TẠI:
{menu_context}
"""

    client = genai.Client(api_key=api_key)
    contents = []
    for message in history[-16:]:
        contents.append({
            "role": "user" if message["role"] == "user" else "model",
            "parts": [{"text": message["content"]}],
        })
    # Prompt hiện tại được thêm riêng vì history truyền vào chưa chứa câu hỏi mới.
    contents.append({"role": "user", "parts": [{"text": prompt}]})
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config={"system_instruction": system_instruction, "temperature": 0.65},
    )
    return response.text or "Mộc AI chưa tạo được câu trả lời. Bạn thử hỏi lại nhé."


def render_chatbot(history_key: str, audience: str, title: str):
    st.subheader(title)
    if not get_secret("GEMINI_API_KEY"):
        st.info("Chatbot đang chờ cấu hình GEMINI_API_KEY trong Streamlit Secrets.")
    for message in st.session_state[history_key]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input(
        "Hỏi Mộc AI về menu, giá món hoặc gợi ý combo..." if audience == "customer"
        else "Nhập câu hỏi cho Mộc AI...",
        key=f"{history_key}_input",
    )
    if prompt:
        st.session_state[history_key].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Mộc AI đang suy nghĩ..."):
                try:
                    answer = ask_gemini(prompt, st.session_state[history_key][:-1], audience)
                except Exception as exc:
                    answer = f"Không thể kết nối Gemini: {exc}"
                st.markdown(answer)
        st.session_state[history_key].append({"role": "assistant", "content": answer})


# =========================================================
# 10. THANH ĐIỀU HƯỚNG
# =========================================================

with st.sidebar:
    st.markdown("## ☕ MỘC POS")
    st.caption("Mộc hiện đại · kem, xanh lá, nâu cà phê")
    app_mode = st.radio(
        "CHẾ ĐỘ SỬ DỤNG", ["Khách hàng", "Nhân viên"],
        horizontal=True, key="app_mode",
    )
    if app_mode == "Khách hàng":
        page = "Khách hàng"
        st.caption("Chọn món, gửi đơn và trò chuyện với Mộc AI.")
    elif not st.session_state.staff_authenticated:
        page = "Đăng nhập nhân viên"
    else:
        page = st.radio(
            "DANH MỤC NHÂN VIÊN",
            ["Bán hàng", "Màn hình pha chế", "Sản phẩm",
             "Lịch sử hóa đơn", "Báo cáo", "Cài đặt", "Chatbot AI"],
            key="staff_page",
        )
        if st.button("Đăng xuất nhân viên", use_container_width=True):
            st.session_state.staff_authenticated = False
            st.rerun()
    st.divider()
    st.caption("Mộc POS · Mini Point of Sale")


# =========================================================
# 11. ĐĂNG NHẬP NHÂN VIÊN
# =========================================================

if page == "Đăng nhập nhân viên":
    st.markdown("""
    <div class="hero"><h1>Khu vực nhân viên</h1>
    <p>Nhập mã PIN để truy cập bán hàng và quản lý cửa hàng.</p></div>
    """, unsafe_allow_html=True)
    staff_pin = get_secret("STAFF_PIN")
    if not staff_pin:
        st.error("Chưa cấu hình STAFF_PIN trong Streamlit Secrets.")
    else:
        with st.form("staff_login_form"):
            entered_pin = st.text_input("Mã PIN nhân viên", type="password")
            login = st.form_submit_button("Đăng nhập", type="primary")
            if login:
                if entered_pin and entered_pin == str(staff_pin):
                    st.session_state.staff_authenticated = True
                    st.success("Đăng nhập thành công.")
                    st.rerun()
                else:
                    st.error("Mã PIN không chính xác.")
    st.info("Khách hàng có thể chuyển về chế độ Khách hàng ở thanh bên.")


# =========================================================
# 12. KHU VỰC KHÁCH HÀNG - MENU, GIỎ HÀNG, CHATBOT AI
# =========================================================

elif page == "Khách hàng":
    shop_title = get_setting("shop_name", "MỘC COFFEE & TEA")
    st.markdown(
        f'<div class="hero"><h1>☕ {html.escape(shop_title)}</h1>'
        '<p>Chọn món yêu thích · Tùy chỉnh khẩu vị · Đặt món nhanh chóng</p></div>',
        unsafe_allow_html=True,
    )
    st.image(
        "https://raw.githubusercontent.com/quachminhvu05-sketch/App-tinh-tien-quan-tra-sua/main/banner_moc.png",
        use_container_width=True,
    )

    # Hồ sơ khách được lưu trong phiên sử dụng hiện tại; không yêu cầu đăng nhập.
    profile = st.session_state.customer_profile
    with st.expander("👤 Thông tin khách hàng", expanded=not bool(profile.get("phone"))):
        with st.form("customer_profile_form"):
            profile_name = st.text_input("Tên của bạn", value=profile.get("name", ""), key="profile_name_input")
            profile_phone = st.text_input("Số điện thoại", value=profile.get("phone", ""), key="profile_phone_input", max_chars=15)
            profile_saved = st.form_submit_button("Lưu thông tin", type="primary")
            if profile_saved:
                digits = "".join(ch for ch in profile_phone if ch.isdigit())
                if not profile_name.strip() or len(digits) < 9:
                    st.error("Vui lòng nhập tên và số điện thoại hợp lệ.")
                else:
                    st.session_state.customer_profile = {
                        "name": profile_name.strip(), "phone": profile_phone.strip()
                    }
                    st.success("Đã lưu thông tin trong phiên sử dụng này.")
                    st.rerun()

    try:
        customer_products = get_products(True)
        customer_toppings = get_toppings(True)
    except Exception as exc:
        st.error(f"Không thể tải thực đơn: {exc}")
        customer_products, customer_toppings = pd.DataFrame(), pd.DataFrame()

    if customer_products.empty:
        st.info("Thực đơn đang được cập nhật. Vui lòng quay lại sau.")
    else:
        f1, f2 = st.columns([1, 2])
        group = f1.selectbox("Danh mục", ["Tất cả"] + CATEGORIES, key="customer_group")
        search = f2.text_input("Tìm món", placeholder="Bạn muốn dùng món gì?", key="customer_search")
        visible = customer_products.copy()
        if group != "Tất cả":
            visible = visible[visible["category"] == group]
        if search:
            visible = visible[visible["name"].str.contains(search, case=False, na=False)]

        st.subheader("Thực đơn của Mộc")
        if visible.empty:
            st.info("Không tìm thấy món phù hợp.")
        else:
            cols = st.columns(4)
            for i, (_, product) in enumerate(visible.iterrows()):
                with cols[i % 4]:
                    with st.container(border=True):
                        st.image(safe_image(product), use_container_width=True)
                        st.markdown(f"**{product['name']}**")
                        st.caption(product["category"])
                        st.markdown(f"**{money(product['price'])}**")
                        favorite_ids = st.session_state.customer_favorites
                        is_favorite = str(product["id"]) in favorite_ids
                        if st.button(
                            "♥ Đã thích" if is_favorite else "♡ Yêu thích",
                            key=f"customer_fav_{product['id']}",
                            type="primary" if is_favorite else "secondary",
                            use_container_width=True,
                        ):
                            if is_favorite:
                                st.session_state.customer_favorites.remove(str(product["id"]))
                            else:
                                st.session_state.customer_favorites.append(str(product["id"]))
                            st.rerun()

            selected_id = st.selectbox(
                "Chọn món để tùy chỉnh", visible["id"].tolist(),
                format_func=lambda x: (
                    f"{visible[visible.id == x].iloc[0]['name']} · "
                    f"{money(visible[visible.id == x].iloc[0]['price'])}"
                ),
                key="customer_selected_product",
            )
            product = visible[visible["id"] == selected_id].iloc[0]
            is_drink = product["category"] == "Nước uống"
            with st.container(border=True):
                left, right = st.columns([1, 2])
                left.image(safe_image(product), use_container_width=True)
                with right:
                    st.markdown(f"### {product['name']}")
                    st.markdown(f"**{money(product['price'])}**")
                    with st.form("customer_add_to_cart"):
                        qty = st.number_input("Số lượng", 1, 20, 1, key="customer_qty")
                        if is_drink:
                            a, b = st.columns(2)
                            size = a.selectbox("Size", list(DRINK_SIZES), key="customer_size")
                            sugar = b.selectbox("Đường", ["0%", "25%", "50%", "75%", "100%"], index=2, key="customer_sugar")
                            ice = st.selectbox("Lượng đá", ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"], index=2, key="customer_ice")
                            temperature = st.radio("Nhiệt độ", ["Lạnh", "Nóng"], horizontal=True, key="customer_temperature")
                            topping_map = {}
                            if not customer_toppings.empty:
                                st.caption("Topping thêm")
                                topping_choices = st.multiselect(
                                    "Chọn topping", customer_toppings["name"].tolist(),
                                    key="customer_topping_choices",
                                )
                                topping_map = {
                                    row["name"]: int(row["price"])
                                    for _, row in customer_toppings.iterrows()
                                }
                            else:
                                topping_choices = []
                        else:
                            size, sugar, ice, temperature = (
                                "Không áp dụng", "Không áp dụng",
                                "Không áp dụng", "Không áp dụng",
                            )
                            topping_choices, topping_map = [], {}
                            st.caption("Món ăn không cần tùy chỉnh size, đường hoặc đá.")
                        note = st.text_input("Ghi chú món", placeholder="Ví dụ: ít ngọt, đóng gói riêng...")
                        add = st.form_submit_button("＋ Thêm vào giỏ", type="primary", use_container_width=True)
                        if add:
                            topping_price = sum(topping_map.get(x, 0) for x in topping_choices)
                            size_price = DRINK_SIZES.get(size, 0) if is_drink else 0
                            unit_price = int(product["price"]) + size_price + topping_price
                            st.session_state.customer_cart.append({
                                "key": uuid.uuid4().hex, "name": product["name"],
                                "category": product["category"], "image_url": product.get("image_url", ""),
                                "size": size, "size_price": size_price,
                                "toppings": topping_choices, "toppings_price": topping_price,
                                "sugar": sugar, "ice": ice, "temperature": temperature,
                                "quantity": int(qty), "unit_price": unit_price,
                                "line_total": unit_price * int(qty), "note": note.strip(),
                            })
                            st.success("Đã thêm món vào giỏ hàng.")
                            st.rerun()

    st.divider()
    st.subheader("🛒 Giỏ hàng của bạn")
    if not st.session_state.customer_cart:
        st.info("Giỏ hàng đang trống.")
    else:
        for i, item in enumerate(st.session_state.customer_cart):
            with st.container(border=True):
                a, b, c = st.columns([4, 1, 1])
                a.markdown(f"**{item['name']}**")
                a.caption(f"{item['size']} · Topping: {', '.join(item['toppings']) or 'Không'}")
                qty = b.number_input("SL", 1, 20, int(item["quantity"]), key=f"customer_qty_{item['key']}")
                item["quantity"] = int(qty)
                item["line_total"] = int(item["unit_price"]) * int(qty)
                c.markdown(f"**{money(item['line_total'])}**")
                if st.button("Xóa món", key=f"customer_remove_{item['key']}"):
                    st.session_state.customer_cart.pop(i)
                    st.rerun()

        customer_total = sum(int(x["line_total"]) for x in st.session_state.customer_cart)
        st.markdown(f"### Tổng cộng: {money(customer_total)}")
        with st.form("customer_checkout_form"):
            customer_name = st.text_input(
                "Tên người đặt", value=st.session_state.customer_profile.get("name", ""),
                key="customer_checkout_name",
            )
            customer_phone = st.text_input(
                "Số điện thoại", value=st.session_state.customer_profile.get("phone", ""),
                key="customer_checkout_phone",
            )
            customer_note = st.text_area("Ghi chú đơn hàng", placeholder="Ví dụ: nhận tại quầy...")
            submit_order = st.form_submit_button("GỬI ĐƠN ĐẾN QUẦY", type="primary", use_container_width=True)
            if submit_order:
                if not customer_name.strip() or not customer_phone.strip():
                    st.error("Vui lòng nhập tên và số điện thoại.")
                else:
                    totals = calculate_total(customer_total, "Không giảm", 0, 0, 0)
                    try:
                        new_id = save_order(
                            st.session_state.customer_cart, customer_name, customer_phone,
                            "Khách hàng", customer_note, totals, "Không giảm", 0, 0,
                            customer_total, "Thanh toán tại quầy", order_status="Mới",
                        )
                        new_order = get_order(new_id)
                        st.session_state.customer_cart = []
                        st.success(
                            f"Đặt món thành công! Mã đơn: "
                            f"{new_order.get('invoice_code') if new_order else new_id}. "
                            "Vui lòng thanh toán tại quầy."
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Không thể gửi đơn: {exc}")

    st.divider()
    st.markdown(
        '<div class="favorites-heading">'
        '<div class="heart">♥</div>'
        '<div><h3>Món bạn yêu thích</h3>'
        '<p>Lưu lại những món bạn muốn thưởng thức lần sau.</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )
    favorite_ids = st.session_state.customer_favorites
    if not favorite_ids:
        st.markdown(
            '<div class="favorite-empty">♡ Bạn chưa lưu món nào. '
            'Hãy nhấn nút “Yêu thích” ở món bất kỳ để thêm vào danh sách này.</div>',
            unsafe_allow_html=True,
        )
    else:
        try:
            all_products = get_products(True)
            favorite_products = all_products[all_products["id"].astype(str).isin(favorite_ids)]
            if favorite_products.empty:
                st.markdown(
                    '<div class="favorite-empty">Danh sách yêu thích hiện chưa có món đang bán.</div>',
                    unsafe_allow_html=True,
                )
            else:
                fav_cols = st.columns(min(3, len(favorite_products)))
                for i, (_, fav) in enumerate(favorite_products.iterrows()):
                    with fav_cols[i % len(fav_cols)]:
                        with st.container(border=True):
                            st.image(safe_image(fav), use_container_width=True)
                            st.markdown(
                                f'<div class="favorite-product-name">{html.escape(str(fav["name"]))}</div>',
                                unsafe_allow_html=True,
                            )
                            st.markdown(
                                f'<div class="favorite-product-price">{html.escape(money(fav["price"]))}</div>',
                                unsafe_allow_html=True,
                            )
        except Exception as exc:
            st.warning(f"Chưa tải được danh sách yêu thích: {exc}")

    st.divider()
    st.subheader("📦 Tra cứu đơn hàng")
    st.caption("Nhập mã đơn và số điện thoại đã dùng khi đặt hàng để xem trạng thái. Mộc không hiển thị lịch sử chỉ dựa trên số điện thoại nhằm bảo vệ riêng tư.")
    with st.form("customer_track_order_form"):
        track_code = st.text_input("Mã đơn hàng", placeholder="Ví dụ: POS-260630-...")
        track_phone = st.text_input(
            "Số điện thoại đặt hàng",
            value=st.session_state.customer_profile.get("phone", ""),
            key="customer_track_phone",
        )
        track_submit = st.form_submit_button("Tra cứu đơn", type="primary")
        if track_submit:
            if not track_code.strip() or not track_phone.strip():
                st.warning("Vui lòng nhập cả mã đơn và số điện thoại.")
            else:
                try:
                    tracked = db_rows(
                        supabase.table("orders").select("*")
                        .eq("invoice_code", track_code.strip())
                        .eq("customer_phone", track_phone.strip()).limit(1).execute()
                    )
                    if not tracked:
                        st.error("Không tìm thấy đơn hàng phù hợp. Vui lòng kiểm tra lại thông tin.")
                    else:
                        order = tracked[0]
                        status = order.get("order_status", "Đang xử lý")
                        st.success(f"Đơn {order.get('invoice_code')} · Trạng thái: {status}")
                        st.write(f"**Ngày đặt:** {order.get('created_at', '—')}")
                        st.write(f"**Tổng tiền:** {money(order.get('total', 0))}")
                        if status == "Hoàn tất":
                            st.info("Đơn hàng đã hoàn tất. Cảm ơn bạn đã ủng hộ Mộc!")
                        elif status == "Đã hủy":
                            st.warning("Đơn hàng này đã bị hủy. Vui lòng liên hệ cửa hàng nếu cần hỗ trợ.")
                        else:
                            st.info("Mộc đang xử lý đơn hàng của bạn.")
                except Exception as exc:
                    st.error(f"Không thể tra cứu đơn hàng: {exc}")

    st.divider()
    render_chatbot("customer_chat_history", "customer", "💬 Mộc AI - Trợ lý tư vấn khách hàng")
    if st.button("Xóa lịch sử trò chuyện", key="clear_customer_chat"):
        st.session_state.customer_chat_history = []
        st.rerun()


# =========================================================
# 13. BÁN HÀNG NHÂN VIÊN
# =========================================================

elif page == "Bán hàng":
    st.markdown("""
    <div class="hero"><h1>🧾 Bán hàng tại quầy</h1>
    <p>Chọn sản phẩm, tùy chỉnh món và thanh toán.</p></div>
    """, unsafe_allow_html=True)

    try:
        products = get_products(True)
        toppings_df = get_toppings(True)
    except Exception as exc:
        st.error(f"Không tải được dữ liệu bán hàng: {exc}")
        products, toppings_df = pd.DataFrame(), pd.DataFrame()

    menu_col, cart_col = st.columns([1.1, 1], gap="large")
    with menu_col:
        st.subheader("🍽️ Thực đơn")
        group = st.radio("Nhóm sản phẩm", ["Tất cả"] + CATEGORIES, horizontal=True, key="pos_group")
        search = st.text_input("Tìm kiếm món", placeholder="Nhập tên sản phẩm...", key="pos_search")
        filtered = products.copy()
        if not filtered.empty:
            if group != "Tất cả":
                filtered = filtered[filtered["category"] == group]
            if search:
                filtered = filtered[filtered["name"].str.contains(search, case=False, na=False)]
        if filtered.empty:
            st.info("Không có sản phẩm trong nhóm này.")
        else:
            cards = st.columns(3)
            for i, (_, p) in enumerate(filtered.iterrows()):
                with cards[i % 3]:
                    with st.container(border=True):
                        st.image(safe_image(p), use_container_width=True)
                        st.markdown(f"**{p['name']}**")
                        st.caption(f"{p['category']} · {money(p['price'])}")
            selected_id = st.selectbox(
                "Chọn sản phẩm", filtered["id"].tolist(),
                format_func=lambda x: f"{filtered[filtered.id == x].iloc[0]['name']} · {money(filtered[filtered.id == x].iloc[0]['price'])}",
                key="pos_selected_product",
            )
            selected = filtered[filtered["id"] == selected_id].iloc[0]
            is_drink = selected["category"] == "Nước uống"
            with st.form("pos_add_item"):
                quantity = st.number_input("Số lượng", 1, 99, 1)
                if is_drink:
                    a, b = st.columns(2)
                    size = a.selectbox("Kích cỡ", list(DRINK_SIZES))
                    sugar = b.selectbox("Đường", ["0%", "25%", "50%", "75%", "100%"], index=2)
                    ice = st.selectbox("Lượng đá", ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"], index=2)
                    temperature = st.radio("Nhiệt độ", ["Lạnh", "Nóng"], horizontal=True)
                    topping_options = {
                        f"{r['name']} (+{money(r['price'])})": (r["name"], int(r["price"]))
                        for _, r in toppings_df.iterrows()
                    } if not toppings_df.empty else {}
                    selected_toppings = st.multiselect("Topping", list(topping_options))
                else:
                    size = sugar = ice = temperature = "Không áp dụng"
                    topping_options, selected_toppings = {}, []
                    st.caption("Món ăn không cần chọn size, đường, đá hoặc topping.")
                note = st.text_input("Ghi chú món")
                add = st.form_submit_button("＋ Thêm vào giỏ", type="primary", use_container_width=True)
                if add:
                    topping_list = [topping_options[x] for x in selected_toppings]
                    topping_names = [x[0] for x in topping_list]
                    topping_price = sum(x[1] for x in topping_list)
                    size_price = DRINK_SIZES.get(size, 0) if is_drink else 0
                    unit_price = int(selected["price"]) + size_price + topping_price
                    st.session_state.cart.append({
                        "key": uuid.uuid4().hex, "name": selected["name"],
                        "category": selected["category"], "image_url": selected.get("image_url", ""),
                        "size": size, "size_price": size_price, "toppings": topping_names,
                        "toppings_price": topping_price, "sugar": sugar, "ice": ice,
                        "temperature": temperature, "quantity": int(quantity),
                        "unit_price": unit_price, "line_total": unit_price * int(quantity),
                        "note": note.strip(),
                    })
                    st.success("Đã thêm sản phẩm vào giỏ.")
                    st.rerun()

    with cart_col:
        st.subheader("🛒 Giỏ hàng")
        if not st.session_state.cart:
            st.info("Chưa có sản phẩm.")
        else:
            for i, item in enumerate(st.session_state.cart):
                with st.container(border=True):
                    a, b = st.columns([5, 1])
                    a.markdown(f"**{i+1}. {item['name']}**")
                    a.caption(f"{item['size']} · {item['sugar']} · {item['ice']} · Topping: {', '.join(item['toppings']) or 'Không'}")
                    if item.get("note"):
                        a.caption(f"Ghi chú: {item['note']}")
                    if b.button("🗑️", key=f"pos_remove_{item['key']}"):
                        st.session_state.cart.pop(i)
                        st.rerun()
                    q, p = st.columns([1, 2])
                    qty = q.number_input("SL", 1, 99, int(item["quantity"]), key=f"pos_qty_{item['key']}")
                    item["quantity"] = int(qty)
                    item["line_total"] = int(item["unit_price"]) * int(qty)
                    p.markdown(f"**{money(item['line_total'])}**")
            if st.button("Xóa toàn bộ giỏ hàng", use_container_width=True):
                st.session_state.cart = []
                st.rerun()

        subtotal = sum(int(x["line_total"]) for x in st.session_state.cart)
        st.divider()
        st.subheader("💳 Thanh toán")
        discount_type = st.selectbox("Giảm giá", ["Không giảm", "Phần trăm", "Số tiền"])
        discount_value = 0
        if discount_type == "Phần trăm":
            discount_value = st.number_input("Mức giảm (%)", 0.0, 100.0, 0.0)
        elif discount_type == "Số tiền":
            discount_value = st.number_input("Mức giảm (VND)", 0, value=0, step=5000)
        surcharge = st.number_input("Phụ thu (VND)", 0, value=0, step=1000)
        vat_enabled = st.checkbox("Áp dụng VAT", value=False)
        vat_percent = st.number_input("VAT (%)", 0.0, 100.0, 8.0) if vat_enabled else 0.0
        totals = calculate_total(subtotal, discount_type, discount_value, surcharge, vat_percent)
        st.markdown(
            f'<div class="metric-card"><div class="metric-label">TỔNG THANH TOÁN</div>'
            f'<div class="metric-value">{money(totals["total"])}</div>'
            f'<div class="metric-label">Tiền hàng: {money(subtotal)}<br>'
            f'Giảm giá: {money(totals["discount"])}<br>Phụ thu: {money(surcharge)}<br>'
            f'VAT: {money(totals["vat"])}</div></div>',
            unsafe_allow_html=True,
        )
        customer_name = st.text_input("Tên khách hàng", key="pos_customer_name")
        customer_phone = st.text_input("Số điện thoại", key="pos_customer_phone")
        staff = st.text_input("Nhân viên", value="Thu ngân", key="pos_staff")
        order_note = st.text_area("Ghi chú đơn hàng", key="pos_order_note")
        payment_method = st.selectbox("Phương thức thanh toán", PAYMENT_METHODS)
        received = st.number_input("Tiền khách đưa (VND)", 0, value=int(totals["total"]), step=1000)
        st.caption(f"Tiền thừa: **{money(max(0, int(received)-totals['total']))}**")
        if st.button("✓ XÁC NHẬN THANH TOÁN", type="primary", use_container_width=True):
            if not st.session_state.cart:
                st.error("Giỏ hàng đang trống.")
            elif received < totals["total"]:
                st.error(f"Khách còn thiếu {money(totals['total']-received)}.")
            else:
                try:
                    order_id = save_order(
                        st.session_state.cart, customer_name, customer_phone, staff,
                        order_note, totals, discount_type, discount_value, vat_percent,
                        int(received), payment_method, "Hoàn tất",
                    )
                    st.session_state.last_order_id = order_id
                    st.session_state.cart = []
                    st.success("Thanh toán thành công.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Không thể lưu hóa đơn: {exc}")

    if st.session_state.last_order_id:
        order = get_order(st.session_state.last_order_id)
        if order:
            st.divider()
            st.subheader("✅ Hóa đơn vừa tạo")
            st.success(f"{order['invoice_code']} · Tổng tiền: {money(order['total'])}")
            items = get_order_items(order["id"])
            st.download_button(
                "⬇ TẢI HÓA ĐƠN PDF", data=create_pdf(order, items),
                file_name=f"{order['invoice_code']}.pdf", mime="application/pdf",
            )
            with st.expander("Xem chi tiết hóa đơn"):
                st.dataframe(items, use_container_width=True, hide_index=True)


# =========================================================
# 14. MÀN HÌNH PHA CHẾ
# =========================================================

elif page == "Màn hình pha chế":
    st.markdown("""
    <div class="hero"><h1>🧋 Màn hình pha chế</h1>
    <p>Theo dõi đơn mới và cập nhật tiến độ thực hiện.</p></div>
    """, unsafe_allow_html=True)
    try:
        result = supabase.table("orders").select("*").order("id", desc=True).limit(150).execute()
        kitchen = pd.DataFrame(db_rows(result))
    except Exception as exc:
        st.error(f"Không thể tải đơn: {exc}")
        kitchen = pd.DataFrame()

    if kitchen.empty:
        st.info("Chưa có đơn hàng.")
    else:
        if "order_status" not in kitchen.columns:
            st.error("Thiếu cột order_status trong bảng orders.")
        else:
            status_filter = st.radio("Lọc đơn", ["Tất cả"] + ORDER_STATUSES, horizontal=True)
            active = kitchen.copy()
            if status_filter != "Tất cả":
                active = active[active["order_status"].fillna("Mới") == status_filter]
            for _, row in active.iterrows():
                order = row.to_dict()
                with st.container(border=True):
                    a, b = st.columns([3, 1])
                    a.markdown(f"### {order.get('invoice_code', 'Đơn hàng')}")
                    a.caption(f"{order.get('created_at', '')} · {order.get('customer_name') or 'Khách lẻ'} · {order.get('customer_phone') or ''}")
                    b.markdown(f"**{money(order.get('total', 0))}**")
                    items = get_order_items(order["id"])
                    if not items.empty:
                        for _, item in items.iterrows():
                            st.write(f"**{item['quantity']} × {item['product_name']}** — {item.get('size') or ''}")
                            if item.get("toppings") and item.get("toppings") != "Không":
                                st.caption(f"Topping: {item['toppings']}")
                            if item.get("note"):
                                st.caption(f"Ghi chú: {item['note']}")
                    if order.get("note"):
                        st.info(f"Ghi chú đơn: {order['note']}")
                    current = order.get("order_status") or "Mới"
                    next_status = st.selectbox(
                        "Trạng thái", ORDER_STATUSES,
                        index=ORDER_STATUSES.index(current) if current in ORDER_STATUSES else 0,
                        key=f"kitchen_status_{order['id']}",
                    )
                    if st.button("Lưu trạng thái", key=f"kitchen_save_{order['id']}"):
                        try:
                            supabase.table("orders").update({"order_status": next_status}).eq("id", order["id"]).execute()
                            st.success("Đã cập nhật trạng thái.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Không cập nhật được: {exc}")


# =========================================================
# 15. QUẢN LÝ SẢN PHẨM VÀ TOPPING
# =========================================================

elif page == "Sản phẩm":
    st.markdown("""
    <div class="hero"><h1>Quản lý sản phẩm</h1>
    <p>Thêm, sửa, ẩn hoặc xóa sản phẩm và topping.</p></div>
    """, unsafe_allow_html=True)
    tab1, tab2 = st.tabs(["Sản phẩm", "Topping"])
    with tab1:
        all_products = get_products(False)
        if not all_products.empty:
            cols = [c for c in ["id", "name", "category", "price", "active", "image_url"] if c in all_products.columns]
            st.dataframe(all_products[cols], use_container_width=True, hide_index=True)
        else:
            st.info("Chưa có sản phẩm.")
        with st.expander("＋ Thêm sản phẩm"):
            with st.form("new_product"):
                name = st.text_input("Tên sản phẩm")
                category = st.selectbox("Nhóm sản phẩm", CATEGORIES)
                price = st.number_input("Giá bán (VND)", 0, value=30000, step=1000)
                image_url = st.text_input("Đường dẫn ảnh (không bắt buộc)")
                add = st.form_submit_button("Thêm sản phẩm", type="primary")
                if add:
                    if not name.strip():
                        st.error("Vui lòng nhập tên sản phẩm.")
                    else:
                        try:
                            supabase.table("products").insert({
                                "name": name.strip(), "category": category, "price": int(price),
                                "active": 1, "image_url": image_url.strip() or PRODUCT_IMAGE_URLS.get(
                                    name.strip(), CATEGORY_IMAGE_URLS.get(category, "")
                                ),
                            }).execute()
                            st.success("Đã thêm sản phẩm.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Lỗi thêm sản phẩm: {exc}")
        if not all_products.empty:
            with st.expander("Sửa sản phẩm"):
                pid = st.selectbox("Chọn sản phẩm", all_products["id"].tolist(),
                                   format_func=lambda x: all_products[all_products.id == x].iloc[0]["name"])
                p = all_products[all_products.id == pid].iloc[0]
                with st.form("edit_product"):
                    new_name = st.text_input("Tên", value=str(p["name"]))
                    new_category = st.selectbox("Nhóm", CATEGORIES,
                        index=CATEGORIES.index(p["category"]) if p["category"] in CATEGORIES else 0)
                    new_price = st.number_input("Giá", 0, value=int(p["price"]), step=1000)
                    active = st.checkbox("Đang kinh doanh", value=bool(p["active"]))
                    new_image = st.text_input("Đường dẫn ảnh", value=str(p.get("image_url") or ""))
                    save = st.form_submit_button("Lưu thay đổi")
                    if save:
                        if not new_name.strip():
                            st.error("Tên không được để trống.")
                        else:
                            try:
                                supabase.table("products").update({
                                    "name": new_name.strip(), "category": new_category,
                                    "price": int(new_price), "active": 1 if active else 0,
                                    "image_url": new_image.strip(),
                                }).eq("id", pid).execute()
                                st.success("Đã cập nhật sản phẩm.")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Lỗi cập nhật: {exc}")
                if st.button("Xóa sản phẩm", key="delete_product"):
                    try:
                        supabase.table("products").delete().eq("id", pid).execute()
                        st.success("Đã xóa sản phẩm.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi xóa sản phẩm: {exc}")

    with tab2:
        all_toppings = get_toppings(False)
        if not all_toppings.empty:
            st.dataframe(all_toppings, use_container_width=True, hide_index=True)
        else:
            st.info("Chưa có topping.")
        with st.expander("＋ Thêm topping"):
            with st.form("new_topping"):
                name = st.text_input("Tên topping")
                price = st.number_input("Giá topping", 0, value=7000, step=1000)
                image_url = st.text_input("Đường dẫn ảnh topping")
                add = st.form_submit_button("Thêm topping")
                if add:
                    if not name.strip():
                        st.error("Hãy nhập tên topping.")
                    else:
                        try:
                            supabase.table("toppings").insert({
                                "name": name.strip(), "price": int(price), "active": 1,
                                "image_url": image_url.strip() or TOPPING_IMAGE_URL,
                            }).execute()
                            st.success("Đã thêm topping.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Không thể thêm topping: {exc}")
        if not all_toppings.empty:
            with st.expander("Sửa topping"):
                tid = st.selectbox("Chọn topping", all_toppings["id"].tolist(),
                                   format_func=lambda x: all_toppings[all_toppings.id == x].iloc[0]["name"])
                t = all_toppings[all_toppings.id == tid].iloc[0]
                with st.form("edit_topping"):
                    new_name = st.text_input("Tên topping", value=str(t["name"]))
                    new_price = st.number_input("Giá", 0, value=int(t["price"]), step=1000)
                    active = st.checkbox("Đang bán", value=bool(t["active"]))
                    new_image = st.text_input("Đường dẫn ảnh", value=str(t.get("image_url") or ""))
                    save = st.form_submit_button("Lưu topping")
                    if save:
                        try:
                            supabase.table("toppings").update({
                                "name": new_name.strip(), "price": int(new_price),
                                "active": 1 if active else 0, "image_url": new_image.strip(),
                            }).eq("id", tid).execute()
                            st.success("Đã cập nhật topping.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Lỗi cập nhật: {exc}")
                if st.button("Xóa topping", key="delete_topping"):
                    try:
                        supabase.table("toppings").delete().eq("id", tid).execute()
                        st.success("Đã xóa topping.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi xóa topping: {exc}")


# =========================================================
# 16. LỊCH SỬ HÓA ĐƠN
# =========================================================

elif page == "Lịch sử hóa đơn":
    st.markdown("""
    <div class="hero"><h1>Lịch sử hóa đơn</h1>
    <p>Tra cứu giao dịch và tải lại hóa đơn PDF.</p></div>
    """, unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    start_date = c1.date_input("Từ ngày", value=date.today() - timedelta(days=30))
    end_date = c2.date_input("Đến ngày", value=date.today())
    keyword = st.text_input("Tìm mã hóa đơn")
    try:
        result = supabase.table("orders").select("*").order("id", desc=True).limit(2000).execute()
        orders = pd.DataFrame(db_rows(result))
    except Exception as exc:
        st.error(f"Không thể tải hóa đơn: {exc}")
        orders = pd.DataFrame()
    if not orders.empty:
        orders["_date"] = pd.to_datetime(orders["created_at"], errors="coerce").dt.date
        orders = orders[(orders["_date"] >= start_date) & (orders["_date"] <= end_date)]
        if keyword:
            orders = orders[orders["invoice_code"].str.contains(keyword, case=False, na=False)]
    if orders.empty:
        st.info("Không tìm thấy hóa đơn.")
    else:
        display_cols = [c for c in ["invoice_code", "created_at", "customer_name", "total", "payment_method", "order_status"] if c in orders.columns]
        st.dataframe(orders[display_cols], use_container_width=True, hide_index=True)
        selected_code = st.selectbox("Chọn hóa đơn", orders["invoice_code"].tolist())
        order = orders[orders["invoice_code"] == selected_code].iloc[0].to_dict()
        st.markdown(f"### Hóa đơn {selected_code}")
        st.write(f"Khách hàng: {order.get('customer_name') or 'Khách lẻ'}")
        st.write(f"Thời gian: {order.get('created_at', '')}")
        st.write(f"Tổng thanh toán: **{money(order.get('total', 0))}**")
        items = get_order_items(order["id"])
        st.dataframe(items, use_container_width=True, hide_index=True)
        st.download_button("⬇ TẢI HÓA ĐƠN PDF", create_pdf(order, items),
                           file_name=f"{selected_code}.pdf", mime="application/pdf")


# =========================================================
# 17. BÁO CÁO DOANH THU
# =========================================================

elif page == "Báo cáo":
    st.markdown("""
    <div class="hero"><h1>Báo cáo doanh thu</h1>
    <p>Chỉ tính các đơn đã hoàn tất, không tính đơn mới hoặc đã hủy.</p></div>
    """, unsafe_allow_html=True)
    period = st.selectbox("Khoảng thời gian", ["Hôm nay", "7 ngày gần nhất", "Tháng này", "Tất cả"])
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
        result = supabase.table("orders").select("*").order("created_at").limit(5000).execute()
        report = pd.DataFrame(db_rows(result))
    except Exception as exc:
        st.error(f"Không thể tải báo cáo: {exc}")
        report = pd.DataFrame()
    if not report.empty:
        report["_date"] = pd.to_datetime(report["created_at"], errors="coerce").dt.date
        report = report[report["_date"] >= start]
        if "order_status" in report.columns:
            report = report[report["order_status"].fillna("Hoàn tất") == "Hoàn tất"]
    if report.empty:
        st.info("Chưa có dữ liệu doanh thu hoàn tất trong khoảng thời gian này.")
    else:
        revenue = int(report["total"].fillna(0).sum())
        count = len(report)
        average = int(revenue / count) if count else 0
        a, b, c = st.columns(3)
        a.metric("Doanh thu", money(revenue))
        b.metric("Số hóa đơn hoàn tất", count)
        c.metric("Trung bình / hóa đơn", money(average))
        report["Ngày"] = pd.to_datetime(report["created_at"], errors="coerce").dt.date.astype(str)
        daily = report.groupby("Ngày", as_index=False)["total"].sum()
        daily.columns = ["Ngày", "Doanh thu"]
        st.subheader("Doanh thu theo ngày")
        st.bar_chart(daily.set_index("Ngày"))
        st.subheader("Phương thức thanh toán")
        payment = report.groupby("payment_method", as_index=False)["total"].sum()
        payment.columns = ["Phương thức", "Doanh thu"]
        st.dataframe(payment, use_container_width=True, hide_index=True)
        st.subheader("Danh sách hóa đơn")
        st.dataframe(report[["invoice_code", "created_at", "total", "payment_method"]],
                     use_container_width=True, hide_index=True)


# =========================================================
# 18. CÀI ĐẶT CỬA HÀNG
# =========================================================

elif page == "Cài đặt":
    st.markdown("""
    <div class="hero"><h1>Cài đặt cửa hàng</h1>
    <p>Thông tin hiển thị trên hóa đơn PDF.</p></div>
    """, unsafe_allow_html=True)
    with st.form("shop_settings"):
        shop_name = st.text_input("Tên quán", value=get_setting("shop_name", "MỘC COFFEE & TEA"))
        shop_address = st.text_input("Địa chỉ", value=get_setting("shop_address", ""))
        shop_phone = st.text_input("Số điện thoại", value=get_setting("shop_phone", ""))
        save = st.form_submit_button("Lưu thông tin", type="primary")
        if save:
            try:
                save_setting("shop_name", shop_name.strip())
                save_setting("shop_address", shop_address.strip())
                save_setting("shop_phone", shop_phone.strip())
                st.success("Đã lưu thông tin cửa hàng.")
            except Exception as exc:
                st.error(f"Không thể lưu cài đặt: {exc}")


# =========================================================
# 19. CHATBOT AI NHÂN VIÊN
# =========================================================

elif page == "Chatbot AI":
    st.markdown("""
    <div class="hero"><h1>Trợ lý AI Mộc POS</h1>
    <p>Tư vấn menu, chăm sóc khách hàng, marketing và vận hành quán.</p></div>
    """, unsafe_allow_html=True)
    a, b = st.columns([5, 1])
    a.caption(f"Model: {GEMINI_MODEL}")
    if b.button("Xóa hội thoại"):
        st.session_state.staff_chat_history = []
        st.rerun()
    render_chatbot("staff_chat_history", "staff", "💬 Trò chuyện với Mộc AI")


# =========================================================
# 20. CHÂN TRANG
# =========================================================

st.sidebar.divider()
st.sidebar.caption("Mộc POS · Mini Point of Sale")
