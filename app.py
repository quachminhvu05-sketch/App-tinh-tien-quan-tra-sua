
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
# 1. CẤU HÌNH
# =========================================================

st.set_page_config(
    page_title="Mộc POS - Quản lý bán hàng",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

GEMINI_MODEL = "gemini-3.5-flash-lite"

CATEGORIES = ["Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"]



