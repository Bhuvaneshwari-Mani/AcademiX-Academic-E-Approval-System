import io
import os
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET

from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


OFFICE_TYPES = {'.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.odt', '.ods', '.odp', '.rtf', '.txt'}
IMAGE_TYPES = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tif', '.tiff', '.webp'}


def _pdf_bytes_from_text(text, title='Document Preview'):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=inch * 0.65,
                            leftMargin=inch * 0.65, topMargin=inch * 0.65,
                            bottomMargin=inch * 0.65)
    styles = getSampleStyleSheet()
    story = [Paragraph(title.replace('&', '&amp;'), styles['Heading1']), Spacer(1, 12)]
    for line in text.replace('\r', '').split('\n'):
        safe = line.strip().replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        story.append(Paragraph(safe or '&nbsp;', styles['BodyText']))
    doc.build(story)
    return buffer.getvalue()


def _extract_docx(path):
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    lines = []
    for paragraph in root.findall('.//w:p', ns):
        text = ''.join(node.text or '' for node in paragraph.findall('.//w:t', ns))
        if text:
            lines.append(text)
    return '\n'.join(lines)


def _extract_pptx(path):
    lines = []
    with zipfile.ZipFile(path) as archive:
        slides = sorted(
            (name for name in archive.namelist() if name.startswith('ppt/slides/slide') and name.endswith('.xml')),
            key=lambda name: int(os.path.basename(name).split('.')[0].replace('slide', '') or 0)
        )
        for slide_name in slides:
            root = ET.fromstring(archive.read(slide_name))
            text_nodes = root.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}t')
            slide_text = [node.text or '' for node in text_nodes if node.text]
            if slide_text:
                lines.append('Slide')
                lines.extend(slide_text)
    return '\n'.join(lines)


def _extract_xlsx(path):
    lines = []
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        shared = []
        if 'xl/sharedStrings.xml' in names:
            root = ET.fromstring(archive.read('xl/sharedStrings.xml'))
            ns = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            for si in root.findall('x:si', ns):
                shared.append(''.join(node.text or '' for node in si.findall('.//x:t', ns)))
        sheet_names = sorted(
            (name for name in names if name.startswith('xl/worksheets/sheet') and name.endswith('.xml')),
            key=lambda name: int(os.path.basename(name).split('.')[0].replace('sheet', '') or 0)
        )
        for sheet_name in sheet_names:
            root = ET.fromstring(archive.read(sheet_name))
            ns = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            lines.append(os.path.basename(sheet_name))
            for row in root.findall('.//x:row', ns):
                values = []
                for cell in row.findall('x:c', ns):
                    value_node = cell.find('x:v', ns)
                    value = value_node.text if value_node is not None else ''
                    if cell.get('t') == 's' and value:
                        value = shared[int(value)]
                    values.append(value)
                if values:
                    lines.append(' | '.join(values))
    return '\n'.join(lines)


def find_libreoffice():
    configured = shutil.which('libreoffice') or shutil.which('soffice')
    if configured:
        return configured
    candidates = [
        r'C:\Program Files\LibreOffice\program\soffice.exe',
        r'C:\Program Files (x86)\LibreOffice\program\soffice.exe',
    ]
    return next((path for path in candidates if os.path.exists(path)), None)


def convert_office_document(source_path, extension):
    office = find_libreoffice()
    if office:
        output_dir = tempfile.mkdtemp(prefix='academix_preview_')
        try:
            subprocess.run(
                [office, '--headless', '--convert-to', 'pdf', '--outdir', output_dir, source_path],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=90,
            )
            pdf_name = os.path.splitext(os.path.basename(source_path))[0] + '.pdf'
            pdf_path = os.path.join(output_dir, pdf_name)
            if os.path.exists(pdf_path):
                with open(pdf_path, 'rb') as pdf_file:
                    return pdf_file.read()
        finally:
            shutil.rmtree(output_dir, ignore_errors=True)

    try:
        if extension == '.docx':
            text = _extract_docx(source_path)
        elif extension == '.pptx':
            text = _extract_pptx(source_path)
        elif extension == '.xlsx':
            text = _extract_xlsx(source_path)
        else:
            with open(source_path, 'rb') as source:
                raw = source.read()
            text = raw.decode('utf-8', errors='replace')
        return _pdf_bytes_from_text(text or 'No readable text was found in this document.')
    except Exception:
        return None


def convert_to_pdf(source_path, original_name):
    extension = os.path.splitext(original_name)[1].lower()

    if extension == '.pdf':
        with open(source_path, 'rb') as source:
            return source.read()

    if extension in IMAGE_TYPES:
        buffer = io.BytesIO()
        with Image.open(source_path) as image:
            image.convert('RGB').save(buffer, 'PDF', resolution=150.0)
        return buffer.getvalue()

    if extension in OFFICE_TYPES:
        return convert_office_document(source_path, extension)

    try:
        with open(source_path, 'rb') as source:
            text = source.read().decode('utf-8', errors='replace')
        return _pdf_bytes_from_text(text)
    except Exception:
        return None
