import os
import requests
import json
from fpdf import FPDF

# 配置信息
API_BASE = "http://127.0.0.1:8787"
PB_BASE = "http://127.0.0.1:8090"

books = [
    {
        "file": "/Users/dingjun/project/health/data/ragdata/863700897-大学生心理健康教育科普读本-唐湘宁-李峻主编.txt",
        "title": "大学生心理健康教育科普读本",
        "category": "科普读本"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/9789241549790-eng.pdf",
        "title": "mhGAP Intervention Guide v2.0",
        "category": "干预指南"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book1.pdf",
        "title": "学生心理保健小手册",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book3.pdf",
        "title": "压力是生活的甜点",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book4.pdf",
        "title": "走你！拖延",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book5.pdf",
        "title": "分手指导手册",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book6.pdf",
        "title": "如何与“极品舍友”相处",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book7.pdf",
        "title": "如何与导师相处全攻略",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book8.pdf",
        "title": "学弱逆袭手册",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/华东师范心理指南_book9.pdf",
        "title": "恋爱指导手册",
        "category": "心理手册"
    },
    {
        "file": "/Users/dingjun/project/health/data/ragdata/疫路心防(电子版含版权)水印(1).pdf",
        "title": "疫路心防",
        "category": "心理防疫"
    }
]

def convert_txt_to_pdf(txt_path):
    pdf_path = txt_path.replace(".txt", ".pdf")
    pdf = FPDF()
    pdf.add_page()
    # 尝试加载中文字体，MacOS 常用路径
    font_path = "/System/Library/Fonts/STHeiti Light.ttc"
    if os.path.exists(font_path):
        pdf.add_font('SourceHan', '', font_path)
        pdf.set_font('SourceHan', '', 12)
    else:
        pdf.set_font('Arial', '', 12)
    
    with open(txt_path, 'r', encoding='utf-8', errors='ignore') as f:
        text = f.read()
        pdf.multi_cell(0, 10, text)
    pdf.output(pdf_path)
    return pdf_path

def upload_and_index():
    for book in books:
        path = book["file"]
        title = book["title"]
        category = book["category"]
        
        if path.endswith(".txt"):
            print(f"转换文本为 PDF: {title}...")
            try:
                path = convert_txt_to_pdf(path)
            except Exception as e:
                print(f"转换失败: {e}")
                continue

        print(f"正在上传并投递: {title}...")
        try:
            with open(path, "rb") as f:
                pb_resp = requests.post(
                    f"{PB_BASE}/api/collections/documents/records",
                    data={"title": title, "category": category, "published": "true"},
                    files={"file": (os.path.basename(path), f, "application/pdf")},
                    timeout=30
                )
                if pb_resp.status_code != 200:
                    print(f"PB 上传失败: {pb_resp.text}")
                    continue
                
                guide_id = pb_resp.json()["id"]
                idx_resp = requests.post(f"{API_BASE}/admin/index/{guide_id}", timeout=60)
                if idx_resp.status_code == 200:
                    print(f"✅ 成功投递并触发索引: {title} (ID: {guide_id})")
                else:
                    print(f"❌ 索引触发失败: {title}, 状态码: {idx_resp.status_code}")
        except Exception as e:
            print(f"处理失败 {title}: {e}")

if __name__ == "__main__":
    upload_and_index()
