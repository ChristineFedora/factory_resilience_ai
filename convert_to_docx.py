"""
Convert WEB_APP_DOCUMENTATION.md to DOCX format with proper formatting
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
import re

def convert_md_to_docx(md_file, docx_file):
    """Convert markdown documentation to Word document"""
    
    doc = Document()
    
    # Read markdown file
    with open(md_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Split by lines
    lines = content.split('\n')
    
    # Process lines
    i = 0
    while i < len(lines):
        line = lines[i]
        
        # Skip empty lines
        if not line.strip():
            i += 1
            continue
        
        # H1 Heading (# )
        if line.startswith('# '):
            heading = line[2:].strip()
            p = doc.add_heading(heading, level=1)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue
        
        # H2 Heading (## )
        if line.startswith('## '):
            heading = line[3:].strip()
            doc.add_heading(heading, level=2)
            i += 1
            continue
        
        # H3 Heading (### )
        if line.startswith('### '):
            heading = line[4:].strip()
            doc.add_heading(heading, level=3)
            i += 1
            continue
        
        # H4 Heading (#### )
        if line.startswith('#### '):
            heading = line[5:].strip()
            doc.add_heading(heading, level=4)
            i += 1
            continue
        
        # Code block (```...```)
        if line.startswith('```'):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                code_lines.append(lines[i])
                i += 1
            
            if code_lines:
                code_text = '\n'.join(code_lines).strip()
                p = doc.add_paragraph(code_text, style='List Number')
                p.paragraph_format.left_indent = Inches(0.5)
                for run in p.runs:
                    run.font.name = 'Courier New'
                    run.font.size = Pt(10)
            i += 1
            continue
        
        # Bullet points
        if line.startswith('- ') or line.startswith('* '):
            text = re.sub(r'^[\-\*]\s+', '', line).strip()
            # Format bold text **text**
            text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
            # Format code `text`
            text = re.sub(r'`(.*?)`', r'\1', text)
            doc.add_paragraph(text, style='List Bullet')
            i += 1
            continue
        
        # Numbered lists
        if re.match(r'^\d+\.\s+', line):
            text = re.sub(r'^\d+\.\s+', '', line).strip()
            # Format bold text
            text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
            # Format code
            text = re.sub(r'`(.*?)`', r'\1', text)
            doc.add_paragraph(text, style='List Number')
            i += 1
            continue
        
        # Tables (simple markdown tables)
        if '|' in line and i + 1 < len(lines) and '---' in lines[i + 1]:
            # Parse table
            header = [cell.strip() for cell in line.split('|')[1:-1]]
            i += 2  # Skip separator
            
            rows = []
            while i < len(lines) and '|' in lines[i]:
                row = [cell.strip() for cell in lines[i].split('|')[1:-1]]
                if row and row[0]:  # Non-empty row
                    rows.append(row)
                i += 1
            
            # Create table
            if header and rows:
                table = doc.add_table(rows=len(rows) + 1, cols=len(header))
                table.style = 'Light Grid Accent 1'
                
                # Add header
                for j, cell_text in enumerate(header):
                    table.rows[0].cells[j].text = cell_text
                
                # Add rows
                for r_idx, row in enumerate(rows, 1):
                    for c_idx, cell_text in enumerate(row):
                        if c_idx < len(table.rows[r_idx].cells):
                            table.rows[r_idx].cells[c_idx].text = cell_text
            
            continue
        
        # Regular paragraph
        if line.strip():
            text = line.strip()
            # Format bold **text**
            text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
            # Format italic *text*
            text = re.sub(r'(?<!\*)\*(.*?)(?<!\*)\*(?!\*)', r'\1', text)
            # Format code `text`
            text = re.sub(r'`(.*?)`', r'\1', text)
            # Format links
            text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)
            
            p = doc.add_paragraph(text)
            p.paragraph_format.space_after = Pt(6)
        
        i += 1
    
    # Save document
    doc.save(docx_file)
    print(f"Successfully created: {docx_file}")


if __name__ == '__main__':
    md_file = r'D:\ust\code\factory_resilience\WEB_APP_DOCUMENTATION.md'
    docx_file = r'D:\ust\code\factory_resilience\WEB_APP_DOCUMENTATION.docx'
    
    try:
        convert_md_to_docx(md_file, docx_file)
        print(f"\n[SUCCESS] Created Word document with updated changes")
        print(f"File: {docx_file}")
        print(f"\nIncludes:")
        print("  - Dependency Graph & Impact Ledger Implementation")
        print("  - Disable Roles After Approval Feature")
        print("  - Investigation Agent & Output Checker")
        print("  - Fallback System Documentation")
        print("  - Three-Tier Analysis Approach")
    except Exception as e:
        print(f"[ERROR] Failed to create DOCX: {e}")
        import traceback
        traceback.print_exc()
