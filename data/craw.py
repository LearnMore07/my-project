import requests
from bs4 import BeautifulSoup
import os
import re

# ---------- 配置已知的直接链接 ----------

# CDC 资源（PDF + PPTX）
direct_files = {
    "CDC_MH_Action_Guide.pdf": "https://www.cdc.gov/mental-health-action-guide/media/pdfs/DASH_MH_Action_Guide_508.pdf",
    "CDC_MH_Action_Getting_Started.pdf": "https://www.cdc.gov/mental-health-action-guide/media/pdfs/2024/04/CDC-MH-Action-Guide_How-to-Get-Started.pdf",
    "CDC_Presentation_Template.pptx": "https://www.cdc.gov/mental-health-action-guide/media/files/2024/04/CDC-MH-Action-Guide_Presentation-Template.pptx"
}

# NIMH facts list page
nimh_base = "https://www.nimh.nih.gov"
nimh_list_url = "https://www.nimh.nih.gov/health/publications/brochures-and-fact-sheets-in-english"

# ---------- 下载目录 ----------

save_dir = "mental_health_resources"
os.makedirs(save_dir, exist_ok=True)

# ---------- 下载函数 ----------

def download_file(url, filename):
    try:
        r = requests.get(url)
        r.raise_for_status()
        with open(os.path.join(save_dir, filename), "wb") as f:
            f.write(r.content)
        print(f"[✔] Saved {filename}")
    except Exception as e:
        print(f"[✖] Failed {filename}: {e}")

# ---------- 1) 下载 CDC 资源 ----------

print("Downloading CDC known files ...")
for name, url in direct_files.items():
    download_file(url, name)

# ---------- 2) 抓取 NIMH 资源列表 PDF ----------

print("\nFetching NIMH fact sheet page ...")
resp = requests.get(nimh_list_url)
soup = BeautifulSoup(resp.text, "html.parser")

links = set()

# 找到所有可能是 PDF 链接
for a in soup.find_all("a", href=True):
    href = a["href"]
    if href.lower().endswith(".pdf"):
        # 有直接 PDF 链接
        full_url = href if href.startswith("http") else nimh_base + href
        links.add(full_url)
    else:
        # 如果是内部 fact sheet 页面，访问并提取 PDF
        if "/health/publications/" in href and not href.lower().endswith((".jpg", ".png")):
            page_url = nimh_base + href
            try:
                page_resp = requests.get(page_url)
                page_soup = BeautifulSoup(page_resp.text, "html.parser")
                for pa in page_soup.find_all("a", href=True):
                    phref = pa["href"]
                    if phref.lower().endswith(".pdf"):
                        full_pdf = phref if phref.startswith("http") else nimh_base + phref
                        links.add(full_pdf)
            except Exception as e:
                print(f"[!] Failed to fetch detail page {page_url}: {e}")

# ---------- 3) 下载抓到的 PDF ----------

print(f"\nFound {len(links)} NIMH PDF resources, downloading ...")

for idx, pdf_url in enumerate(sorted(links)):
    # Generate safe filename
    fname = re.sub(r"[^\w\-\.]", "_", pdf_url.split("/")[-1])
    download_file(pdf_url, f"NIMH_{idx:02d}_{fname}")