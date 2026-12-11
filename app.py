import os
import re
import shutil
import sqlite3
import time

import pandas as pd
import plotly.express as px
import streamlit as st
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# ------------------------------------------------------------------ CONFIG
DB_PATH = "transport.db"
TABLE_DAKAR = "auto"            # Dakar-Auto
TABLE_GAARAAS = "auto_garage"   # Gaaraas

RAW_FILES = {                   # fichiers bruts exportés avec Web Scraper
    "Dakar-Auto": "data/dakar_auto_webscraper.csv",
    "Gaaraas": "data/gaaraas_webscraper.csv",
}

LINK_KOBO = "https://ee.kobotoolbox.org/REMPLACE_PAR_TON_LIEN"
LINK_GOOGLE = "https://docs.google.com/forms/REMPLACE_PAR_TON_LIEN"

st.set_page_config(page_title="Data Collection - Auto Sénégal", layout="wide")

# Thème bleu appliqué directement (fonctionne même sans .streamlit/config.toml)
st.markdown("""
<style>
.stApp { background-color: #E3F2FD; color: #0D1B2A; }
[data-testid="stSidebar"] { background-color: #BBDEFB; }
h1, h2, h3 { color: #0D47A1 !important; }
.stButton > button, .stDownloadButton > button, .stLinkButton a,
[data-testid="stBaseLinkButton-secondary"] {
    background-color: #1565C0 !important; color: #FFFFFF !important; border: none !important;
}
.stButton > button p, .stDownloadButton > button p, .stLinkButton a p,
[data-testid="stBaseLinkButton-secondary"] p { color: #FFFFFF !important; }
</style>
""", unsafe_allow_html=True)

# Graphiques en bleu
px.defaults.color_discrete_sequence = [
    "#0D47A1", "#1565C0", "#1976D2", "#1E88E5", "#42A5F5", "#64B5F6", "#90CAF9", "#BBDEFB"]


# ------------------------------------------------------------------ BASE SQL
@st.cache_data
def load_table(table):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(f"SELECT * FROM {table}", conn)
    conn.close()
    df.columns = df.columns.str.lower()
    return df


def save_to_db(df, table):
    conn = sqlite3.connect(DB_PATH)
    df.to_sql(table, conn, if_exists="append", index=False)
    conn.close()
    st.cache_data.clear()


# ------------------------------------------------------------------ SELENIUM
def get_driver():
    options = Options()
    if st.session_state.get("headless", True):
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=fr")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    chromium = shutil.which("chromium") or shutil.which("chromium-browser")
    chromedriver = shutil.which("chromedriver")
    if chromium and chromedriver:          # cas Streamlit Cloud
        options.binary_location = chromium
        return webdriver.Chrome(service=Service(chromedriver), options=options)
    return webdriver.Chrome(options=options)  # cas local


def scrape_dakar_auto(n_pages):
    driver = get_driver()
    data = []
    try:
        for page in range(1, n_pages + 1):
            driver.get(f"https://dakar-auto.com/senegal/voitures-4?&page={page}")
            time.sleep(2)
            containers = driver.find_elements(By.CSS_SELECTOR, "[class='listing-card']")
            if len(containers) == 0:
                break
            for c in containers:
                try:
                    title = c.find_element(By.CSS_SELECTOR, "h2 a").get_attribute("title").split()
                    attrs = c.find_elements(
                        By.XPATH, ".//ul[@class='listing-card__attribute-list list-inline mb-0']//li")
                    data.append({
                        "brand": title[0],
                        "model": " ".join(title[1:-1]),
                        "year": title[-1],
                        "condition": c.find_element(
                            By.CSS_SELECTOR, "small.badge.badge-pill.badge-primary.ml-2").text,
                        "price": c.find_element(
                            By.CSS_SELECTOR, "h3.listing-card__header__price").text.replace("F CFA", "").strip(),
                        "mileage": attrs[1].text.replace("km", "").strip(),
                        "transmission": attrs[2].text,
                        "fuel_type": attrs[-1].text,
                        "owner": c.find_element(
                            By.XPATH, ".//div[@class='listing-card__footer']//a").text,
                        "image_url": c.find_element(
                            By.XPATH, ".//a[@class='listing-card__aside__inner d-block']//img").get_attribute("src"),
                        "vehicle_category": " ".join(c.find_element(
                            By.CSS_SELECTOR, "h4.listing-card__header__category").text.split()[:-1]),
                    })
                except Exception:
                    pass
    finally:
        driver.quit()
    return pd.DataFrame(data)


def _txt(parent, by, selector, idx=0):
    """Texte d'un élément de la carte, ou None s'il n'existe pas."""
    try:
        return parent.find_elements(by, selector)[idx].get_attribute("textContent").strip()
    except Exception:
        return None


def scrape_gaaraas(n_pages):
    driver = get_driver()
    data, logs = [], []
    try:
        for page in range(1, n_pages + 1):
            driver.get(f"https://www.gaaraas.com/fr/users/dakar-auto?page={page}")
            try:   # attendre l'affichage des annonces (page chargée en JavaScript)
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".common-ad-card")))
            except Exception:
                pass
            # mêmes sélecteurs que le notebook Selenium
            containers = driver.find_elements(By.CSS_SELECTOR, "[class = 'common-ad-card ']")
            if len(containers) == 0:
                containers = driver.find_elements(By.CSS_SELECTOR, ".common-ad-card")
            logs.append(f"page {page}: {len(containers)} cartes")
            if len(containers) == 0:
                break
            for c in containers:
                try:
                    title = c.find_element(By.CSS_SELECTOR, "div h4").get_attribute("title").split()
                    if len(title) < 2:
                        continue
                    mileage = _txt(c, By.CSS_SELECTOR, "div.ad-vehicle-mileage")
                    if mileage:
                        mileage = mileage.strip("KILOMÉTRAGE\n").strip()
                    data.append({
                        "brand": title[1],
                        "model": " ".join(title[2:]) or None,
                        "year": title[0],
                        "price": _txt(c, By.CSS_SELECTOR, "span.price"),
                        "mileage": mileage,
                        "gearbox_type": _txt(c, By.CSS_SELECTOR, "div.transmission span"),
                        "region_of_sale": _txt(c, By.CSS_SELECTOR, "div.location"),
                    })
                except Exception as e:
                    logs.append(f"page {page}: annonce ignorée ({type(e).__name__})")
    finally:
        driver.quit()
    st.session_state["scrape_log"] = logs
    return pd.DataFrame(data)


def clean(df):
    df = df.copy()
    df.columns = df.columns.str.lower()
    for col in ["price", "mileage"]:
        if col in df:
            df[col] = pd.to_numeric(df[col].astype(str).str.replace(r"\D", "", regex=True), errors="coerce")
    if "year" in df:
        df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    return df.drop_duplicates().reset_index(drop=True)


# ------------------------------------------------------------------ PAGE D'ACCUEIL
st.markdown("<h1 style='text-align:center'>MY BEST DATA APP</h1>", unsafe_allow_html=True)
st.markdown("""
This app performs web scraping of car listings from **Dakar-Auto** and **Gaaraas** over multiple pages.
We can also download the raw scraped data, explore a dashboard of the cleaned data and evaluate the app.

* **Python libraries:** streamlit, pandas, selenium, sqlite3, plotly
* **Data sources:** [Dakar-Auto](https://dakar-auto.com/senegal/voitures-4?&page=1) -- [Gaaraas](https://www.gaaraas.com/fr/users/dakar-auto?page=1)
""")

# ------------------------------------------------------------------ BARRE LATERALE
st.sidebar.header("User Input Features")
n_pages = st.sidebar.selectbox("Pages indexes", list(range(1, 101)))
option = st.sidebar.selectbox(
    "Options",
    ["Scrape data using Selenium", "Download scraped data", "Dashboard of the data", "Evaluate the App"],
)

st.sidebar.checkbox("Headless browser (uncheck to see Chrome - local only)", value=True, key="headless")

if "source" not in st.session_state:
    st.session_state.source = "Dakar-Auto"


def choose_source():
    c1, c2 = st.columns(2)
    if c1.button("Dakar-Auto data", use_container_width=True):
        st.session_state.source = "Dakar-Auto"
    if c2.button("Gaaraas data", use_container_width=True):
        st.session_state.source = "Gaaraas"
    st.info(f"Selected source: **{st.session_state.source}**")
    return st.session_state.source


# ------------------------------------------------------------------ OPTIONS
if option == "Scrape data using Selenium":
    source = choose_source()
    if st.button(f"Start scraping ({n_pages} page(s))"):
        st.session_state.pop("scraped", None)
        with st.spinner("Scraping in progress..."):
            raw = scrape_dakar_auto(n_pages) if source == "Dakar-Auto" else scrape_gaaraas(n_pages)
        if raw.empty:
            st.error("No data retrieved.")
            if st.session_state.get("scrape_log"):
                st.caption(" | ".join(st.session_state["scrape_log"][:10]))
        else:
            st.session_state["scraped"] = (source, clean(raw))

    if "scraped" in st.session_state:
        src, df = st.session_state["scraped"]
        st.success(f"{len(df)} listings scraped and cleaned ({src})")
        st.dataframe(df)
        st.download_button("Download data as CSV", df.to_csv(index=False).encode("utf-8"),
                           f"{src}_scrape.csv", "text/csv")
        if st.button("Save to the SQL database"):
            save_to_db(df, TABLE_DAKAR if src == "Dakar-Auto" else TABLE_GAARAAS)
            st.success("Data added to the database.")

elif option == "Download scraped data":
    source = choose_source()
    st.subheader("Raw data (Web Scraper, not cleaned)")
    path = RAW_FILES[source]
    if os.path.exists(path):
        raw_df = pd.read_csv(path)
        st.write(f"Data dimension: {raw_df.shape[0]} rows and {raw_df.shape[1]} columns.")
        st.dataframe(raw_df)
        with open(path, "rb") as f:
            st.download_button("Download data as CSV", f, os.path.basename(path), "text/csv")
    else:
        st.warning(f"File not found: {path}")

elif option == "Dashboard of the data":
    source = choose_source()
    df = load_table(TABLE_DAKAR if source == "Dakar-Auto" else TABLE_GAARAAS)

    c1, c2, c3 = st.columns(3)
    c1.metric("Listings", f"{len(df):,}".replace(",", " "))
    c2.metric("Average price (FCFA)", f"{df['price'].mean():,.0f}".replace(",", " "))
    c3.metric("Brands", df["brand"].nunique())

    top = df["brand"].value_counts().head(5).reset_index()
    top.columns = ["brand", "listings"]
    prix = df.groupby("brand")["price"].mean().sort_values(ascending=False).head(5).reset_index()
    g1, g2 = st.columns(2)
    g1.plotly_chart(px.bar(top, x="brand", y="listings", title="Top 5 brands"), use_container_width=True)
    g2.plotly_chart(px.bar(prix, x="brand", y="price", title="Average price by brand (top 5)"),
                    use_container_width=True)

    st.plotly_chart(px.histogram(df, x="year", title="Listings by year"), use_container_width=True)

    if source == "Dakar-Auto":
        p1, p2 = st.columns(2)
        p1.plotly_chart(px.pie(df, names="fuel_type", title="Fuel type"), use_container_width=True)
        p2.plotly_chart(px.pie(df, names="transmission", title="Transmission"), use_container_width=True)
    else:
        p1, p2 = st.columns(2)
        p1.plotly_chart(px.pie(df, names="gearbox_type", title="Gearbox type"), use_container_width=True)
        p2.plotly_chart(px.pie(df, names="region_of_sale", title="Region of sale"), use_container_width=True)

    st.subheader("Display data dimension")
    st.write(f"Data dimension: {df.shape[0]} rows and {df.shape[1]} columns.")

else:  # Evaluate the App
    st.markdown("<h2 style='text-align:center'>Give your Feedback</h2>", unsafe_allow_html=True)
    k1, k2 = st.columns(2)
    k1.link_button("Kobo Evaluation Form", LINK_KOBO, use_container_width=True)
    k2.link_button("Google Forms Evaluation", LINK_GOOGLE, use_container_width=True)
