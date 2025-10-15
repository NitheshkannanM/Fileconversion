from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import uuid
from pdf2docx import Converter
from docx import Document
from fpdf import FPDF
from PIL import Image
import fitz  # PyMuPDF
import zipfile
import pandas as pd

BASE_DIR = os.getcwd()
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "converted")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER
app.secret_key = "your_secret_key"
CORS(app)

def save_uploaded_file(file_storage, folder):
    ext = file_storage.filename.rsplit(".", 1)[-1].lower()
    filename = f"{uuid.uuid4()}.{ext}"
    path = os.path.join(folder, filename)
    file_storage.save(path)
    return path, filename

@app.route('/')
def home():
    return jsonify({'message': 'Welcome to D3Wizard backend!'})

# PDF to Word
@app.route('/pdf-to-word', methods=['POST'])
def pdf_to_word():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    file = request.files['file']
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'Only PDF files are allowed'}), 400
    in_path, _ = save_uploaded_file(file, UPLOAD_FOLDER)
    out_basename = f"{uuid.uuid4()}.docx"
    out_path = os.path.join(OUTPUT_FOLDER, out_basename)
    try:
        cv = Converter(in_path)
        cv.convert(out_path, start=0, end=None)
        cv.close()
        return jsonify({'download_url': f"/download/{out_basename}"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# Word to PDF
@app.route('/word-to-pdf', methods=['POST'])
def word_to_pdf():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    file = request.files['file']
    if not file.filename.lower().endswith(('.doc', '.docx')):
        return jsonify({'error': 'Only Word files are allowed'}), 400
    in_path, _ = save_uploaded_file(file, UPLOAD_FOLDER)
    out_basename = f"{uuid.uuid4()}.pdf"
    out_path = os.path.join(OUTPUT_FOLDER, out_basename)
    try:
        doc = Document(in_path)
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        for para in doc.paragraphs:
            text = para.text or ""
            safe_text = text.encode('latin-1', 'replace').decode('latin-1')
            pdf.multi_cell(0, 10, safe_text)
        pdf.output(out_path)
        return jsonify({'download_url': f"/download/{out_basename}"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# PDF to Images (ZIP)
@app.route('/pdf-to-image', methods=['POST'])
def pdf_to_image():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    file = request.files['file']
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'Only PDF files are allowed'}), 400
    in_path, _ = save_uploaded_file(file, UPLOAD_FOLDER)
    unique_id = str(uuid.uuid4())
    image_folder = os.path.join(OUTPUT_FOLDER, unique_id)
    os.makedirs(image_folder, exist_ok=True)
    try:
        doc = fitz.open(in_path)
        image_paths = []
        for i in range(doc.page_count):
            pix = doc[i].get_pixmap(dpi=200)
            img_path = os.path.join(image_folder, f"page_{i + 1}.png")
            pix.save(img_path)
            image_paths.append(img_path)
        zip_path = os.path.join(OUTPUT_FOLDER, f"{unique_id}.zip")
        with zipfile.ZipFile(zip_path, "w") as zipf:
            for img in image_paths:
                zipf.write(img, arcname=os.path.basename(img))
        return jsonify({'download_url': f"/download/{unique_id}.zip"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# Images to PDF
@app.route('/image-to-pdf', methods=['POST'])
def image_to_pdf():
    if 'files' not in request.files:
        return jsonify({'error': 'No image files uploaded'}), 400
    files = request.files.getlist('files')
    valid_files = [f for f in files if f.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.webp'))]
    if not valid_files:
        return jsonify({'error': 'No valid image files found'}), 400
    pdf = FPDF(unit='mm', format='A4')
    try:
        for f in valid_files:
            img = Image.open(f.stream).convert("RGB")
            page_w, page_h = 210.0, 297.0
            img_w, img_h = img.size
            aspect = img_w / img_h if img_h else 1.0
            if aspect > (page_w / page_h):
                w = page_w
                h = w / aspect
            else:
                h = page_h
                w = h * aspect
            temp_name = f"{uuid.uuid4()}.jpg"
            temp_path = os.path.join(UPLOAD_FOLDER, temp_name)
            img.save(temp_path, format="JPEG")
            pdf.add_page()
            x = (page_w - w) / 2
            y = (page_h - h) / 2
            pdf.image(temp_path, x=x, y=y, w=w, h=h)
        out_basename = f"{uuid.uuid4()}_images.pdf"
        out_path = os.path.join(OUTPUT_FOLDER, out_basename)
        pdf.output(out_path)
        return jsonify({'download_url': f"/download/{out_basename}"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# PNG to JPG (ZIP)
@app.route('/png-to-jpg', methods=['POST'])
def png_to_jpg():
    if 'files' not in request.files:
        return jsonify({'error': 'No PNG files uploaded'}), 400
    files = request.files.getlist('files')
    valid_files = [f for f in files if f.filename.lower().endswith('.png')]
    if not valid_files:
        return jsonify({'error': 'No PNG files received'}), 400
    zip_id = str(uuid.uuid4())
    zip_path = os.path.join(OUTPUT_FOLDER, f"{zip_id}_jpgs.zip")
    try:
        with zipfile.ZipFile(zip_path, 'w') as zipf:
            for f in valid_files:
                img = Image.open(f.stream).convert("RGB")
                filename = f"{uuid.uuid4()}.jpg"
                tmp_path = os.path.join(OUTPUT_FOLDER, filename)
                img.save(tmp_path, "JPEG")
                zipf.write(tmp_path, arcname=filename)
        return jsonify({'download_url': f"/download/{zip_id}_jpgs.zip"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# JPG to PNG (ZIP)
@app.route('/jpg-to-png', methods=['POST'])
def jpg_to_png():
    if 'files' not in request.files:
        return jsonify({'error': 'No JPG files uploaded'}), 400
    files = request.files.getlist('files')
    valid_files = [f for f in files if f.filename.lower().endswith(('.jpg', '.jpeg'))]
    if not valid_files:
        return jsonify({'error': 'No JPG files received'}), 400
    out_dir = os.path.join(OUTPUT_FOLDER, str(uuid.uuid4()))
    os.makedirs(out_dir, exist_ok=True)
    converted = []
    try:
        for f in valid_files:
            img = Image.open(f.stream).convert("RGB")
            base = os.path.splitext(f.filename)[0]
            new_name = f"{base}.png"
            out_path = os.path.join(out_dir, new_name)
            img.save(out_path, "PNG")
            converted.append(out_path)
        zip_path = os.path.join(OUTPUT_FOLDER, f"{uuid.uuid4()}_jpg_to_png.zip")
        with zipfile.ZipFile(zip_path, "w") as zipf:
            for path in converted:
                zipf.write(path, arcname=os.path.basename(path))
        return jsonify({'download_url': f"/download/{os.path.basename(zip_path)}"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# Excel to Word
@app.route('/excel-to-word', methods=['POST'])
def excel_to_word():
    if 'file' not in request.files:
        return jsonify({'error': 'No Excel file uploaded'}), 400
    file = request.files['file']
    if not file.filename.lower().endswith(('.xls', '.xlsx')):
        return jsonify({'error': 'Only Excel files allowed'}), 400
    in_path, _ = save_uploaded_file(file, UPLOAD_FOLDER)
    out_basename = f"{uuid.uuid4()}_converted.docx"
    out_path = os.path.join(OUTPUT_FOLDER, out_basename)
    try:
        df = pd.read_excel(in_path)
        doc = Document()
        doc.add_heading("Converted Excel Data", level=1)
        table = doc.add_table(rows=1, cols=len(df.columns))
        hdr_cells = table.rows[0].cells
        for i, col in enumerate(df.columns):
            hdr_cells[i].text = str(col)
        for _, row in df.iterrows():
            cells = table.add_row().cells
            for i, item in enumerate(row):
                cells[i].text = str(item)
        doc.save(out_path)
        return jsonify({'download_url': f"/download/{out_basename}"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# Word to Excel
@app.route('/word-to-excel', methods=['POST'])
def word_to_excel():
    if 'file' not in request.files:
        return jsonify({'error': 'No Word file uploaded'}), 400
    file = request.files['file']
    if not file.filename.lower().endswith('.docx'):
        return jsonify({'error': 'Only DOCX files allowed'}), 400
    in_path, _ = save_uploaded_file(file, UPLOAD_FOLDER)
    out_basename = f"{uuid.uuid4()}_converted.xlsx"
    out_path = os.path.join(OUTPUT_FOLDER, out_basename)
    try:
        doc = Document(in_path)
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        if not paragraphs:
            return jsonify({'error': 'The Word document is empty or has no readable paragraphs.'}), 400
        df = pd.DataFrame(paragraphs, columns=["Paragraph"])
        df.to_excel(out_path, index=False)
        return jsonify({'download_url': f"/download/{out_basename}"})
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

# Extract text from PDF
@app.route('/extract-text', methods=['POST'])
def extract_text():
    if 'file' not in request.files:
        return jsonify({'error': 'No PDF file uploaded'}), 400
    file = request.files['file']
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'Only PDF files are allowed'}), 400
    in_path, _ = save_uploaded_file(file, UPLOAD_FOLDER)
    out_basename = f"{uuid.uuid4()}_extracted.txt"
    out_path = os.path.join(OUTPUT_FOLDER, out_basename)
    try:
        doc = fitz.open(in_path)
        full_text = []
        for page in doc:
            full_text.append(page.get_text())
        doc.close()
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(full_text))
        return jsonify({'download_url': f"/download/{out_basename}"})
    except Exception as e:
        return jsonify({'error': f'Extraction failed: {str(e)}'}), 500

@app.route('/download/<path:filename>')
def download_file(filename):
    converted_path = os.path.join(OUTPUT_FOLDER, filename)
    upload_path = os.path.join(UPLOAD_FOLDER, filename)
    if os.path.exists(converted_path):
        return send_from_directory(OUTPUT_FOLDER, filename, as_attachment=True)
    if os.path.exists(upload_path):
        return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)
    return jsonify({"error": "File not found"}), 404

if __name__ == '__main__':
    app.run(debug=True)