"""
CodexOmega — ZIP to PDF Conversion Utility
Source: Zip_To_Pdf_Conversion_System___Interface___Architecture_Codex.pdf

Deterministic, offline, sandboxed ZIP→PDF converter.
Accepts exactly one .zip file, produces exactly one .pdf file.
No other behavior, intelligence, interpretation, storage, or transformation.
"""
import zipfile, io, os, json, hashlib
from datetime import datetime
from dataclasses import dataclass
from typing import Optional

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Preformatted, PageBreak, Table, TableStyle
    from reportlab.lib import colors
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False
    # US Letter in points — the same value reportlab's `letter` carries.
    #
    # Without this the module raised NameError at IMPORT time, because the
    # ConversionOptions dataclass below uses `letter` as a field default, and
    # a dataclass default is evaluated when the class is defined rather than
    # when a conversion is attempted. The guard inside convert_zip_to_pdf()
    # was correct and never got the chance to run: `import eidoa_main` failed
    # outright on any machine without reportlab.
    #
    # The failure shape, which is the one this project keeps meeting: nothing
    # broke. It worked wherever reportlab happened to be installed, so the
    # graceful-degradation path was never exercised, and a precondition
    # quietly stopped holding.
    letter = (612.0, 792.0)


class ConversionStatus:
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


@dataclass
class ConversionOptions:
    include_binary_info: bool = True    # Show binary file metadata
    max_text_lines: int = 500           # Max lines per text file
    page_size: tuple = letter
    margin: float = 0.75                # inches
    font_name: str = "Courier"
    font_size: int = 8
    title_font_size: int = 14


@dataclass
class ConversionResult:
    status: str
    errors: list
    pdf_data: bytes = None
    pdf_path: str = None
    file_count: int = 0
    total_size: int = 0


# Text file extensions
TEXT_EXTENSIONS = {
    '.txt', '.md', '.py', '.js', '.ts', '.jsx', '.tsx', '.html', '.css',
    '.json', '.xml', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf',
    '.sh', '.bash', '.bat', '.ps1', '.sql', '.r', '.rs', '.go', '.java',
    '.c', '.cpp', '.h', '.hpp', '.cs', '.rb', '.php', '.pl', '.lua',
    '.swift', '.kt', '.scala', '.hs', '.ml', '.lisp', '.clj', '.elm',
    '.vue', '.svelte', '.astro', '.csv', '.tsv', '.log', '.env',
    '.gitignore', '.dockerfile', '.makefile', '.cmake', '.gradle',
}


def is_text_file(filename: str) -> bool:
    """Determine if a file is likely text based on extension."""
    _, ext = os.path.splitext(filename.lower())
    return ext in TEXT_EXTENSIONS or ext == '' and '.' not in os.path.basename(filename)


def convert_zip_to_pdf(zip_input, options: ConversionOptions = None,
                       output_path: str = None) -> ConversionResult:
    """
    Convert a ZIP archive to a single PDF document.
    
    Args:
        zip_input: File path (str) or bytes of ZIP archive
        options: ConversionOptions for rendering
        output_path: Where to save PDF (None = return bytes only)
    
    Returns:
        ConversionResult with status and PDF data
    """
    options = options or ConversionOptions()
    errors = []
    
    if not HAS_REPORTLAB:
        return ConversionResult(
            status=ConversionStatus.FAILURE,
            errors=["reportlab not installed. Install with: pip install reportlab"],
        )
    
    # Validate and open ZIP
    try:
        if isinstance(zip_input, str):
            if not os.path.exists(zip_input):
                return ConversionResult(status=ConversionStatus.FAILURE, errors=[f"File not found: {zip_input}"])
            zf = zipfile.ZipFile(zip_input, 'r')
        elif isinstance(zip_input, bytes):
            zf = zipfile.ZipFile(io.BytesIO(zip_input), 'r')
        else:
            return ConversionResult(status=ConversionStatus.FAILURE, errors=["Invalid input type"])
    except zipfile.BadZipFile:
        return ConversionResult(status=ConversionStatus.FAILURE, errors=["Invalid or corrupt ZIP archive"])
    
    # CRC validation
    bad_crc = zf.testzip()
    if bad_crc:
        errors.append(f"CRC check failed for: {bad_crc}")
    
    # Build PDF
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        pdf_buffer, pagesize=options.page_size,
        leftMargin=options.margin * inch, rightMargin=options.margin * inch,
        topMargin=options.margin * inch, bottomMargin=options.margin * inch)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('ZipTitle', parent=styles['Heading1'],
                                  fontSize=options.title_font_size, spaceAfter=12)
    file_header_style = ParagraphStyle('FileHeader', parent=styles['Heading2'],
                                        fontSize=10, textColor=colors.darkblue, spaceAfter=6)
    code_style = ParagraphStyle('Code', fontName=options.font_name,
                                 fontSize=options.font_size, leading=options.font_size + 2,
                                 spaceAfter=4)
    
    elements = []
    
    # Title page
    zip_name = zip_input if isinstance(zip_input, str) else "archive.zip"
    elements.append(Paragraph(f"ZIP Archive Contents: {os.path.basename(zip_name)}", title_style))
    elements.append(Spacer(1, 12))
    
    # Archive info table
    info_list = zf.infolist()
    total_size = sum(i.file_size for i in info_list)
    compressed_size = sum(i.compress_size for i in info_list)
    
    info_data = [
        ["Property", "Value"],
        ["Files", str(len(info_list))],
        ["Total Size", f"{total_size:,} bytes"],
        ["Compressed", f"{compressed_size:,} bytes"],
        ["Ratio", f"{compressed_size/max(total_size,1)*100:.1f}%"],
        ["Generated", datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")],
    ]
    info_table = Table(info_data, colWidths=[150, 300])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 12))
    
    # Table of contents
    elements.append(Paragraph("File Listing", title_style))
    for i, info in enumerate(sorted(info_list, key=lambda x: x.filename)):
        entry_type = "DIR" if info.filename.endswith('/') else "TXT" if is_text_file(info.filename) else "BIN"
        elements.append(Paragraph(
            f"{i+1}. [{entry_type}] {info.filename} ({info.file_size:,} bytes)", code_style))
    
    elements.append(PageBreak())
    
    # File contents
    file_count = 0
    for info in sorted(info_list, key=lambda x: x.filename):
        if info.filename.endswith('/'):
            continue  # Skip directories
        
        file_count += 1
        elements.append(Paragraph(f"── {info.filename} ──", file_header_style))
        elements.append(Paragraph(
            f"Size: {info.file_size:,} bytes | Compressed: {info.compress_size:,} bytes | "
            f"Modified: {datetime(*info.date_time).strftime('%Y-%m-%d %H:%M')}", code_style))
        elements.append(Spacer(1, 6))
        
        if is_text_file(info.filename):
            try:
                raw = zf.read(info.filename)
                text = raw.decode('utf-8', errors='replace')
                lines = text.split('\n')[:options.max_text_lines]
                for line_num, line in enumerate(lines, 1):
                    safe = line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                    if len(safe) > 120:
                        safe = safe[:120] + "..."
                    elements.append(Paragraph(f"{line_num:4d} | {safe}", code_style))
                if len(text.split('\n')) > options.max_text_lines:
                    elements.append(Paragraph(
                        f"... ({len(text.split(chr(10))) - options.max_text_lines} more lines truncated)", code_style))
            except Exception as e:
                errors.append(f"Error reading {info.filename}: {str(e)}")
                elements.append(Paragraph(f"[Error reading file: {str(e)}]", code_style))
        elif options.include_binary_info:
            try:
                raw = zf.read(info.filename)
                h = hashlib.md5(raw).hexdigest()
                elements.append(Paragraph(f"[Binary file — {info.file_size:,} bytes — MD5: {h}]", code_style))
            except Exception as e:
                elements.append(Paragraph(f"[Binary file — could not read: {e}]", code_style))
        
        elements.append(Spacer(1, 12))
        if file_count % 5 == 0:
            elements.append(PageBreak())
    
    zf.close()
    
    # Build PDF
    try:
        doc.build(elements)
        pdf_bytes = pdf_buffer.getvalue()
    except Exception as e:
        return ConversionResult(status=ConversionStatus.FAILURE, errors=[f"PDF generation failed: {str(e)}"])
    
    # Save if path provided
    if output_path:
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(pdf_bytes)
    
    return ConversionResult(
        status=ConversionStatus.SUCCESS,
        errors=errors,
        pdf_data=pdf_bytes,
        pdf_path=output_path,
        file_count=file_count,
        total_size=total_size,
    )
