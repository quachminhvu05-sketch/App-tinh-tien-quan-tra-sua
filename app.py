# -*- coding: utf-8 -*-
import os
import html
import psycopg2
from psycopg2.extras import DictCursor
import uuid
from datetime import datetime, date, timedelta
from io import BytesIO

import pandas as pd
import streamlit as st
from google import genai

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

# ========================= CẤU HÌNH =========================
# Ứng dụng kết nối trực tiếp PostgreSQL của Supabase bằng Database URL.
# Không dùng anon/publishable key ở đây. Database URL phải được giữ trong Streamlit Secrets.

st.set_page_config(
    page_title="Mộc POS - Quản lý bán hàng",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

SUPABASE_DB_URL = os.getenv("SUPABASE_DB_URL", "")
GEMINI_MODEL = "gemini-3.5-flash-lite"

CATEGORIES = ["Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"]
DRINK_SIZES = {"S": 0, "M": 5000, "L": 10000}



