import streamlit as st
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
from urllib.parse import urlparse, urljoin
import pandas as pd

# Configuración de la página
st.set_page_config(
    page_title="Auditor de Enlazado Interno SEO",
    page_icon="🔍",
    layout="wide"
)

st.title("🔍 Auditor de Enlazado Interno vs. Sitemap XML")
st.markdown("""
Esta herramienta analiza si las URLs contenidas en un **Sitemap XML** están siendo enlazadas de manera efectiva desde una **página destino (Hub/Categoría)**.
""")

# Formulario de parámetros en el sidebar o cuerpo
with st.sidebar:
    st.header("⚙️ Configuración")
    target_url = st.text_input(
        "URL de la página a auditar:",
        value="https://www.homyspace.com/alquiler/espana/todas-nuestras-ciudades"
    )
    sitemap_url = st.text_input(
        "URL del Sitemap XML:",
        value="https://www.homyspace.com/sitemap/places.xml"
    )
    user_agent = st.text_input(
        "User-Agent:",
        value="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    btn_analyze = st.button("🚀 Analizar Enlazado", type="primary")

def normalize_url(url):
    """Normaliza la URL quitando barra final y query params para comparar limpiamente."""
    if not url:
        return ""
    parsed = urlparse(url.strip())
    path = parsed.path.rstrip('/')
    return f"{parsed.scheme}://{parsed.netloc}{path}"

@st.cache_data(show_spinner=False)
def get_sitemap_urls(url, headers):
    """Obtiene y extrae las URLs de un sitemap XML."""
    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()
    
    # Intentar parsear XML
    root = ET.fromstring(response.content)
    # Manejar namespaces habituales de sitemaps XML
    namespaces = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    
    urls = []
    # Buscar etiquetas <loc>
    for loc in root.findall('.//ns:loc', namespaces):
        if loc.text:
            urls.append(loc.text.strip())
            
    # Si no encontró con namespace, buscar directo
    if not urls:
        for loc in root.findall('.//loc'):
            if loc.text:
                urls.append(loc.text.strip())
                
    return urls

@st.cache_data(show_spinner=False)
def get_page_links(url, headers):
    """Obtiene todos los enlaces href de la página especificada."""
    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()
    
    soup = BeautifulSoup(response.text, 'html.parser')
    links = set()
    
    for a_tag in soup.find_all('a', href=True):
        href = a_tag['href'].strip()
        # Convertir rutas relativas a absolutas
        full_url = urljoin(url, href)
        links.add(full_url)
        
    return links

if btn_analyze:
    with st.spinner("Descargando sitemap y analizando página HTML..."):
        try:
            headers = {"User-Agent": user_agent}
            
            # 1. Obtener URLs del Sitemap
            sitemap_raw_urls = get_sitemap_urls(sitemap_url, headers)
            sitemap_norm_map = {normalize_url(u): u for u in sitemap_raw_urls}
            sitemap_set = set(sitemap_norm_map.keys())
            
            # 2. Obtener enlaces en la página destino
            page_raw_links = get_page_links(target_url, headers)
            page_norm_set = {normalize_url(u) for u in page_raw_links}
            
            # 3. Comparaciones
            found_set = sitemap_set.intersection(page_norm_set)
            missing_set = sitemap_set - page_norm_set
            
            total_sitemap = len(sitemap_set)
            total_found = len(found_set)
            total_missing = len(missing_set)
            pct_coverage = (total_found / total_sitemap * 100) if total_sitemap > 0 else 0
            
            # 4. Mostrar Métricas
            st.subheader("📊 Resumen del Análisis")
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("URLs en Sitemap", total_sitemap)
            col2.metric("Enlazadas en Página", total_found)
            col3.metric("Faltantes de Enlazar", total_missing)
            col4.metric("Cobertura", f"{pct_coverage:.1f}%")
            
            st.divider()
            
            # 5. Tablas de resultados
            tab1, tab2, tab3 = st.tabs([
                f"❌ Faltantes en Página ({total_missing})", 
                f"✅ Enlazadas ({total_found})", 
                "📁 Todas las URLs"
            ])
            
            # DataFrames
            df_missing = pd.DataFrame([{"URL Sitemap": sitemap_norm_map[u], "Estado": "No Enlazada"} for u in missing_set])
            df_found = pd.DataFrame([{"URL Sitemap": sitemap_norm_map[u], "Estado": "Enlazada"} for u in found_set])
            
            df_all = pd.DataFrame([
                {"URL Sitemap": orig_url, "Enlazada en Página": "Sí" if norm_url in page_norm_set else "No"}
                for norm_url, orig_url in sitemap_norm_map.items()
            ])
            
            with tab1:
                st.warning("Las siguientes URLs existen en el sitemap XML pero NO se encontró un enlace directo en la página analizada:")
                st.dataframe(df_missing, use_container_width=True)
                
            with tab2:
                st.success("URLs del sitemap localizadas con éxito dentro de la página:")
                st.dataframe(df_found, use_container_width=True)
                
            with tab3:
                st.dataframe(df_all, use_container_width=True)
                
            # Descargas CSV
            csv_data = df_all.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Descargar Reporte Completo (CSV)",
                data=csv_data,
                file_name="reporte_enlazado_sitemap.csv",
                mime="text/csv"
            )

        except Exception as e:
            st.error(f"Ocurrió un error durante el análisis: {str(e)}")