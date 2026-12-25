import os
import sys
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Preformatted, PageBreak, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

def generate_pdf(output_filename="LYKA_Source_Code.pdf"):
    doc = SimpleDocTemplate(
        output_filename,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor('#7C3AED'),
        spaceAfter=12
    )

    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#4B5563'),
        spaceAfter=24
    )

    file_heading = ParagraphStyle(
        'FileHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#111827'),
        spaceBefore=16,
        spaceAfter=8
    )

    code_style = ParagraphStyle(
        'CodeStyle',
        fontName='Courier',
        fontSize=8,
        leading=10,
        textColor=colors.HexColor('#1E293B'),
        backColor=colors.HexColor('#F8FAFC'),
        borderColor=colors.HexColor('#E2E8F0'),
        borderWidth=0.5,
        borderPadding=6,
        spaceAfter=12
    )

    story = []

    # Cover Header
    story.append(Paragraph("LYKA — Complete Source Code Document", title_style))
    story.append(Paragraph("Enterprise HRMS + SalesFlow CRM Microservices Architecture Codebase", subtitle_style))
    story.append(Spacer(1, 12))

    # Priority files list
    files_to_include = [
        # Root & configs
        "verify.py",
        "requirements.txt",
        "docker-compose.yml",
        "pyrightconfig.json",
        
        # SalesFlow CRM
        "salesflow/app.py",
        "salesflow/config.py",
        "salesflow/database.py",
        "salesflow/models.py",
        "salesflow/seed.py",
        "salesflow/routes/agents.py",
        "salesflow/routes/deals.py",
        "salesflow/routes/outbox.py",
        "salesflow/services/event_service.py",
        "salesflow/services/outbox_service.py",

        # HRMS
        "hrms/app.py",
        "hrms/config.py",
        "hrms/database.py",
        "hrms/models.py",
        "hrms/state.py",
        "hrms/seed.py",
        "hrms/routes/events.py",
        "hrms/routes/commissions.py",
        "hrms/routes/quarantine.py",
        "hrms/routes/reconciliation.py",
        "hrms/routes/workspace.py",
        "hrms/routes/chaos.py",
        "hrms/services/commission_service.py",

        # Automated Tests
        "tests/test_hrms_down_scenario.py",
        "tests/test_idempotency.py",
        "tests/test_outbox.py",
        "tests/test_quarantine.py",
        "tests/test_sequence.py"
    ]

    base_dir = os.path.dirname(os.path.abspath(__file__))

    for rel_path in files_to_include:
        full_path = os.path.join(base_dir, rel_path)
        if not os.path.exists(full_path):
            continue

        try:
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()

            story.append(Paragraph(f"📁 {rel_path}", file_heading))
            
            # Wrap content in Preformatted block
            # Truncate lines if extremely long to fit PDF
            formatted_lines = []
            for line in content.splitlines():
                if len(line) > 110:
                    line = line[:107] + "..."
                formatted_lines.append(line)
            
            clean_text = "\n".join(formatted_lines)
            
            # Divide into chunks if code is massive to avoid ReportLab Flowable Overflow
            max_chunk_size = 3000
            if len(clean_text) > max_chunk_size:
                chunks = [clean_text[i:i+max_chunk_size] for i in range(0, len(clean_text), max_chunk_size)]
                for chunk in chunks:
                    story.append(Preformatted(chunk, code_style))
            else:
                story.append(Preformatted(clean_text, code_style))

            story.append(Spacer(1, 10))

        except Exception as e:
            story.append(Paragraph(f"Error reading {rel_path}: {e}", subtitle_style))

    doc.build(story)
    print(f"PDF generated successfully: {output_filename}")

if __name__ == '__main__':
    generate_pdf()
