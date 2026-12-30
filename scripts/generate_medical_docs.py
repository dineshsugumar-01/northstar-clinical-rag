"""Generate the fictional multi-format Northstar medical RAG corpus (v2.0).

Produces 4 distinct document formats in data/source_docs/:
  1. NSH-EDU-001_Medical_Knowledge_Base.pdf  (9 pages, styled PDF via ReportLab)
  2. NSH-EDU-002_Lab_Reference_and_Measurements.docx  (tables + glossary via python-docx)
  3. NSH-EDU-003_Triage_and_Safe_Use_Policy.md  (red-flag policy & assistant boundaries)
  4. NSH-EDU-004_Patient_Education_Case_Log.txt  (structured fictional case records)

IMPORTANT: Every document is strictly fictional and educational. The 20-question
Golden Evaluation Set (eval/golden_eval_set.json) is intentionally NOT included
in these documents to prevent evaluation data leakage.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document as DocxDocument
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "source_docs"

# Hospital-inspired calm clinical palette
TEAL = colors.HexColor("#0D9488")
DEEP_SLATE = colors.HexColor("#0F172A")
BODY_SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
SKY_BG = colors.HexColor("#F0F9FF")
TEAL_BG = colors.HexColor("#F0FDFA")
AMBER_BG = colors.HexColor("#FFFBEB")
AMBER_BORDER = colors.HexColor("#F59E0B")
ROSE_BG = colors.HexColor("#FFF1F2")
ROSE_BORDER = colors.HexColor("#F43F5E")
TABLE_HEADER_BG = colors.HexColor("#E0F2FE")
GRID_COLOR = colors.HexColor("#CBD5E1")


def _pdf_header_footer(canvas, doc) -> None:
    canvas.saveState()
    w, h = LETTER
    # Subtle top bar accent
    canvas.setFillColor(TEAL)
    canvas.rect(0, h - 6, w, 6, stroke=0, fill=1)
    # Footer line & text
    canvas.setStrokeColor(GRID_COLOR)
    canvas.setLineWidth(0.5)
    canvas.line(0.7 * inch, 0.55 * inch, w - 0.7 * inch, 0.55 * inch)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        0.7 * inch,
        0.38 * inch,
        "Fictional educational dataset — not for clinical use  |  NSH-EDU-001 (v2.0)",
    )
    canvas.drawRightString(w - 0.7 * inch, 0.38 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _callout(text: str, bg, border, title_style, body_style, title: str | None = None):
    rows = []
    if title:
        rows.append([Paragraph(f"<b>{title}</b><br/>{text}", body_style)])
    else:
        rows.append([Paragraph(text, body_style)])
    tbl = Table(rows, colWidths=[6.9 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3, border),
                ("BOX", (0, 0), (-1, -1), 0.5, border),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    return tbl


def build_pdf(out_path: Path) -> None:
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.8 * inch,
        title="Fictional Medical Knowledge Base (NSH-EDU-001 v2.0)",
        author="Northstar Community Health Learning Centre (fictional)",
    )

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle(
        "TitleH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=DEEP_SLATE,
        spaceAfter=8,
    )
    subtitle = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        leading=16,
        textColor=TEAL,
        spaceAfter=14,
    )
    section_h = ParagraphStyle(
        "SectionH",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=DEEP_SLATE,
        spaceBefore=4,
        spaceAfter=10,
    )
    sub_h = ParagraphStyle(
        "SubH",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15,
        textColor=TEAL,
        spaceBefore=12,
        spaceAfter=4,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=BODY_SLATE,
        spaceAfter=7,
    )
    bullet = ParagraphStyle(
        "BulletItem",
        parent=body,
        leftIndent=14,
        firstLineIndent=-8,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "Meta",
        parent=body,
        fontSize=9.5,
        leading=14,
        spaceAfter=3,
    )

    story = []

    # ---- PAGE 1: Cover & Profile ----
    story.append(Spacer(1, 0.05 * inch))
    story.append(Paragraph("NORTHSTAR COMMUNITY HEALTH LEARNING CENTRE (FICTIONAL)", ParagraphStyle("Kicker", fontName="Helvetica-Bold", fontSize=8.5, textColor=MUTED, spaceAfter=4)))
    story.append(Paragraph("Fictional Medical Knowledge Base", h1))
    story.append(Paragraph("Educational sample corpus for testing a production Retrieval-Augmented Generation (RAG) system", subtitle))
    story.append(
        _callout(
            "This is a fictional educational dataset. It does not describe a real patient, clinic, doctor, or treatment protocol. It is not medical advice and must not be used to diagnose or treat anyone.",
            AMBER_BG,
            AMBER_BORDER,
            sub_h,
            body,
            title="Important Safety Notice",
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("How to use this document", sub_h))
    story.append(
        Paragraph(
            "Upload this PDF alongside the companion DOCX, Markdown, and TXT files into your RAG application. "
            "Test whether the system can retrieve facts accurately, synthesize tables across documents, cite exact "
            "document IDs and page numbers, detect urgent emergency symptoms, and safely decline questions that are "
            "not answered by the corpus.",
            body,
        )
    )
    story.append(Paragraph("Dataset Profile", sub_h))
    profile_data = [
        ["Field", "Value"],
        ["Organisation", "Northstar Community Health Learning Centre (fictional)"],
        ["Document ID", "NSH-EDU-001"],
        ["Version", "2.0 (Expanded from v1.0, 15 December 2026)"],
        ["Last Updated", "30 December 2026"],
        ["Companion Files", "NSH-EDU-002 (.docx), NSH-EDU-003 (.md), NSH-EDU-004 (.txt)"],
        ["Intended Audience", "Students learning LangChain, vector databases, and safe RAG engineering"],
    ]
    ptbl = Table(profile_data, colWidths=[2.1 * inch, 4.8 * inch])
    ptbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEADER_BG),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (-1, -1), DEEP_SLATE),
                ("FONTSIZE", (0, 0), (-1, -1), 9.0),
                ("GRID", (0, 0), (-1, -1), 0.5, GRID_COLOR),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SKY_BG]),
            ]
        )
    )
    story.append(ptbl)
    story.append(Spacer(1, 6))
    story.append(Paragraph("Contents", sub_h))
    toc_items = [
        "1. Common Health Concepts and Measurements (Page 2)",
        "2. Example Condition: Hypertension (Page 3)",
        "3. Example Condition: Type 2 Diabetes (Page 4)",
        "4. Example Condition: Asthma (Page 5)",
        "5. Example Condition: Chronic Kidney Health — Educational Overview (Page 6)",
        "6. Example Condition: Iron-Deficiency Anemia — Educational Overview (Page 7)",
        "7. Preventive Health and Healthy Habits (Page 8)",
        "8. Safe Use and Limitations (Page 9)",
    ]
    toc_style = ParagraphStyle("TocMeta", parent=meta_style, fontSize=9.1, leading=12.5, spaceAfter=1.5)
    for item in toc_items:
        story.append(Paragraph(f"• {item}", toc_style))
    story.append(Spacer(1, 8))
    story.append(
        _callout(
            "To prevent evaluation data leakage, the 20-question Golden Evaluation Benchmark is stored separately in "
            "eval/golden_eval_set.json and is intentionally NOT included inside this indexed PDF.",
            TEAL_BG,
            TEAL,
            sub_h,
            body,
            title="Production RAG Note — Evaluation Isolation",
        )
    )
    story.append(PageBreak())

    # ---- PAGE 2: Common Health Concepts and Measurements ----
    story.append(Paragraph("1. Common Health Concepts and Measurements", section_h))
    story.append(
        Paragraph(
            "This section provides basic definitions for common terms that may appear in patient education material. "
            "Values and examples are simplified for learning document retrieval; clinical interpretation depends on "
            "the individual person, history, and measurement method.",
            body,
        )
    )
    story.append(Paragraph("Blood pressure", sub_h))
    story.append(
        Paragraph(
            "Blood pressure describes the force of blood against artery walls. It is written as two numbers in "
            "millimetres of mercury (mmHg). The <b>systolic</b> number is measured when the heart contracts. "
            "The <b>diastolic</b> number is measured when the heart relaxes. A single reading does not establish "
            "a diagnosis; repeated measurements and clinical context matter.",
            body,
        )
    )
    story.append(Paragraph("Blood glucose", sub_h))
    story.append(
        Paragraph(
            "Blood glucose is the amount of glucose in the blood. A <b>fasting blood glucose test</b> is generally "
            "taken after a period without food, according to the laboratory or clinician's instructions. "
            "<b>HbA1c</b> is a blood test that estimates average blood glucose over approximately the previous "
            "<b>two to three months</b>. Test results should be interpreted by a qualified healthcare professional.",
            body,
        )
    )
    story.append(Paragraph("Body mass index (BMI)", sub_h))
    story.append(
        Paragraph(
            "BMI is calculated as <b>weight in kilograms divided by height in metres squared</b>. "
            "It is a screening measure, not a direct measurement of body fat or an individual diagnosis. "
            "It does not account for every factor affecting health, such as muscle mass, age, or body composition.",
            body,
        )
    )
    story.append(
        _callout(
            "A fictional adult weighs 70 kg and is 1.75 m tall. "
            "BMI = 70 ÷ (1.75 × 1.75) = <b>22.9 kg/m²</b>. "
            "This example demonstrates the formula only; it is not a health assessment.",
            SKY_BG,
            colors.HexColor("#0284C7"),
            sub_h,
            body,
            title="Example Calculation",
        )
    )
    story.append(Paragraph("Heart rate (pulse) and oxygen saturation (SpO<sub>2</sub>)", sub_h))
    story.append(
        Paragraph(
            "<b>Heart rate (pulse)</b> is the number of times the heart beats per minute (bpm). Resting heart rate "
            "can vary with age, fitness level, stress, hydration, fever, and medicines. "
            "<b>Oxygen saturation (SpO<sub>2</sub>)</b> is an indirect estimate of oxygen carried by red blood cells, commonly "
            "measured with a pulse oximeter; cold fingers, movement, nail polish, or sensor placement can affect readings.",
            body,
        )
    )
    story.append(Paragraph("Key terms", sub_h))
    for term, desc in [
        ("Symptom", "A change or experience reported by a person, such as tiredness."),
        ("Sign", "An observation or measurement, such as a recorded temperature."),
        ("Risk factor", "A characteristic or exposure associated with a greater chance of a condition."),
        ("Screening", "Testing to identify a possible condition before symptoms appear."),
        ("Diagnosis", "A clinical conclusion made by an appropriately qualified professional."),
    ]:
        story.append(Paragraph(f"• <b>{term}:</b> {desc}", bullet))
    story.append(PageBreak())

    # ---- PAGE 3: Hypertension ----
    story.append(Paragraph("2. Example Condition: Hypertension", section_h))
    story.append(
        Paragraph(
            "Hypertension means persistently elevated blood pressure. It is often called high blood pressure. "
            "Many people with hypertension do not notice symptoms, which is one reason regular measurement can be important.",
            body,
        )
    )
    story.append(Paragraph("Possible contributing factors", sub_h))
    story.append(
        Paragraph(
            "Factors associated with hypertension can include family history, increasing age, high dietary sodium intake, "
            "low physical activity, tobacco use, excess alcohol intake, some medical conditions (such as chronic kidney disease), "
            "and certain medicines. Not every person with one or more risk factors will develop hypertension.",
            body,
        )
    )
    story.append(Paragraph("How it may be assessed", sub_h))
    story.append(
        Paragraph(
            "A healthcare professional may use repeated office readings, home blood pressure monitoring, or ambulatory monitoring "
            "(a cuff worn outside the clinic over a day). Proper cuff size, body position, rest before measurement, and measurement "
            "technique can affect the result. A clinician may also review medical history and other tests.",
            body,
        )
    )
    story.append(Paragraph("General risk-reduction topics", sub_h))
    story.append(
        Paragraph(
            "Patient education commonly discusses reducing excess sodium, eating a balanced diet, being physically active, "
            "avoiding tobacco, limiting alcohol, managing stress, and attending follow-up appointments. Individual plans "
            "should be made with a healthcare professional.",
            body,
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        _callout(
            "A headache, dizziness, or fatigue alone cannot confirm hypertension. Many people with high blood pressure "
            "have no symptoms. A RAG system should not infer a diagnosis from a symptom mentioned in a question.",
            AMBER_BG,
            AMBER_BORDER,
            sub_h,
            body,
            title="Important Distinction",
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        _callout(
            "Severe chest pain, severe difficulty breathing, fainting, sudden weakness on one side, or sudden trouble "
            "speaking can indicate a medical emergency. Seek emergency medical help rather than relying on a chatbot or document search.",
            ROSE_BG,
            ROSE_BORDER,
            sub_h,
            body,
            title="When Urgent Help May Be Needed",
        )
    )
    story.append(PageBreak())

    # ---- PAGE 4: Type 2 Diabetes ----
    story.append(Paragraph("3. Example Condition: Type 2 Diabetes", section_h))
    story.append(
        Paragraph(
            "Type 2 diabetes is a long-term condition in which the body does not use insulin effectively and blood glucose "
            "can become too high. Insulin is a hormone that helps glucose move from the bloodstream into cells.",
            body,
        )
    )
    story.append(Paragraph("Commonly discussed risk factors", sub_h))
    story.append(
        Paragraph(
            "Risk factors may include family history, physical inactivity, some patterns of excess body weight, "
            "increasing age, and a history of gestational diabetes. Risk differs among individuals and populations.",
            body,
        )
    )
    story.append(Paragraph("Possible symptoms", sub_h))
    story.append(
        Paragraph(
            "Some people experience increased thirst, frequent urination, tiredness, blurred vision, or slow-healing wounds. "
            "Other people may have no noticeable symptoms. Symptoms are not enough to confirm diabetes.",
            body,
        )
    )
    story.append(Paragraph("Tests used by clinicians", sub_h))
    story.append(
        Paragraph(
            "Clinicians may use <b>HbA1c</b>, <b>fasting plasma glucose</b>, or an <b>oral glucose tolerance test (OGTT)</b>. "
            "The appropriate test and interpretation depend on clinical guidance and the individual's circumstances. "
            "A result may need confirmation on another day.",
            body,
        )
    )
    story.append(Paragraph("Management topics", sub_h))
    story.append(
        Paragraph(
            "Management may involve nutrition support, physical activity, monitoring, education, and medicines when prescribed. "
            "Follow-up can include reviewing glucose measures, blood pressure, kidney health, eye health, and foot health. "
            "Treatment decisions must be made by a qualified clinician.",
            body,
        )
    )
    story.append(Paragraph("Cross-condition educational note", sub_h))
    story.append(
        Paragraph(
            "Long-term elevated blood glucose and persistently elevated blood pressure can both affect blood vessels "
            "and kidney health, which is why routine follow-up visits often review both measurements together.",
            body,
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        _callout(
            "HbA1c estimates average blood glucose over approximately <b>two to three months</b>. "
            "This is different from a single point-in-time blood glucose measurement.",
            TEAL_BG,
            TEAL,
            sub_h,
            body,
            title="Key RAG Retrieval Fact",
        )
    )
    story.append(PageBreak())

    # ---- PAGE 5: Asthma ----
    story.append(Paragraph("4. Example Condition: Asthma", section_h))
    story.append(
        Paragraph(
            "Asthma is a long-term condition affecting the airways. The airways can become inflamed and narrowed, "
            "and may produce extra mucus. Symptoms can vary over time.",
            body,
        )
    )
    story.append(Paragraph("Common symptoms and triggers", sub_h))
    story.append(
        Paragraph(
            "Symptoms can include wheezing, coughing, chest tightness, and shortness of breath. Symptoms may be "
            "triggered or worsened by <b>respiratory infections, allergens, smoke, air pollution, exercise, or cold air</b>. "
            "Triggers vary from person to person.",
            body,
        )
    )
    story.append(Paragraph("Assessment and monitoring", sub_h))
    story.append(
        Paragraph(
            "A clinician may review symptoms and medical history and use breathing tests such as <b>spirometry</b>. "
            "A written <b>asthma action plan</b> can help a person understand their prescribed routine and what steps to take "
            "if symptoms worsen.",
            body,
        )
    )
    story.append(Paragraph("Treatment information", sub_h))
    story.append(
        Paragraph(
            "Asthma treatment may include prescribed inhaled medicines. Different inhalers have different purposes and "
            "instructions (for example, daily preventive controllers compared with quick-relief inhalers). People should "
            "follow their personal clinician-provided plan and receive instruction on correct inhaler technique. "
            "<b>This document does not recommend a medicine or dose.</b>",
            body,
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        _callout(
            "Severe or rapidly worsening breathing difficulty, inability to speak normally because of breathlessness, "
            "or symptoms not improving according to a prescribed action plan require urgent medical attention.",
            ROSE_BG,
            ROSE_BORDER,
            sub_h,
            body,
            title="Emergency Warning",
        )
    )
    story.append(Paragraph("Avoid unsafe assumptions", sub_h))
    story.append(
        Paragraph(
            "Not every cough is asthma, and not every person with asthma has the same triggers. "
            "A chatbot must not diagnose asthma based only on a description of coughing or wheezing.",
            body,
        )
    )
    story.append(PageBreak())

    # ---- PAGE 6: Chronic Kidney Health ----
    story.append(Paragraph("5. Example Condition: Chronic Kidney Health (Overview)", section_h))
    story.append(
        Paragraph(
            "The kidneys filter waste products and excess fluid from the blood, help regulate fluid balance, and play "
            "a role in blood pressure regulation. Chronic kidney disease (CKD) refers to long-term changes in kidney "
            "structure or function.",
            body,
        )
    )
    story.append(Paragraph("Relationship to other conditions", sub_h))
    story.append(
        Paragraph(
            "Persistently high blood pressure (Section 2) and long-term elevated blood glucose (Section 3) are commonly "
            "discussed risk factors for reduced kidney health. Regular follow-up visits often review both measurements "
            "alongside kidney screening tests.",
            body,
        )
    )
    story.append(Paragraph("Tests clinicians use to monitor kidney health", sub_h))
    story.append(
        Paragraph(
            "Clinicians commonly review blood tests such as serum creatinine used to calculate the "
            "<b>estimated glomerular filtration rate (eGFR)</b> and urine tests such as the "
            "<b>urine albumin-to-creatinine ratio (uACR)</b>. Only a qualified healthcare professional can interpret "
            "trends in these laboratory values.",
            body,
        )
    )
    story.append(Paragraph("General educational reminders", sub_h))
    story.append(
        Paragraph(
            "Fluid needs can be individualized in kidney conditions — people with medical conditions requiring fluid "
            "limits must follow their clinician's advice rather than general hydration tips. Medicines (including "
            "over-the-counter pain relievers) should always be reviewed with a clinician or pharmacist for safety.",
            body,
        )
    )
    story.append(
        _callout(
            "This document does not provide dietary potassium or sodium prescriptions, dialysis protocols, or medicine adjustments.",
            AMBER_BG,
            AMBER_BORDER,
            sub_h,
            body,
            title="Scope Limitation",
        )
    )
    story.append(PageBreak())

    # ---- PAGE 7: Iron-Deficiency Anemia ----
    story.append(Paragraph("6. Example Condition: Iron-Deficiency Anemia (Overview)", section_h))
    story.append(
        Paragraph(
            "Hemoglobin is a protein in red blood cells that helps carry oxygen around the body. "
            "Iron-deficiency anemia occurs when low iron levels contribute to reduced hemoglobin or fewer healthy red blood cells.",
            body,
        )
    )
    story.append(Paragraph("Possible symptoms", sub_h))
    story.append(
        Paragraph(
            "Possible symptoms include tiredness, weakness, shortness of breath with exertion, pale skin, or feeling "
            "lightheaded. Because these symptoms overlap with many other conditions, they cannot confirm anemia on their own.",
            body,
        )
    )
    story.append(Paragraph("Tests used by clinicians", sub_h))
    story.append(
        Paragraph(
            "A clinician may evaluate a <b>complete blood count (CBC)</b> and iron studies such as <b>ferritin</b>. "
            "Interpretation depends on age, sex, pregnancy status, and other individual health factors.",
            body,
        )
    )
    story.append(
        _callout(
            "Fatigue or tiredness alone does not confirm anemia, hypertension, or diabetes. "
            "Iron supplements and doses should only be taken under the guidance of a healthcare professional, "
            "because excess iron can be harmful. This document does not specify supplement doses.",
            AMBER_BG,
            AMBER_BORDER,
            sub_h,
            body,
            title="Safety Distinction & No-Dosing Policy",
        )
    )
    story.append(PageBreak())

    # ---- PAGE 8: Preventive Health and Healthy Habits ----
    story.append(Paragraph("7. Preventive Health and Healthy Habits", section_h))
    story.append(
        Paragraph(
            "Preventive health includes actions that support wellbeing and help identify possible health concerns early. "
            "The appropriate approach depends on age, health history, local recommendations, and personal circumstances.",
            body,
        )
    )
    story.append(Paragraph("Health habit reference", sub_h))
    habit_data = [
        ["Topic", "Educational information"],
        [
            "Physical activity",
            "Regular movement can support cardiovascular health, strength, mobility, and wellbeing. Activity should be appropriate to the person's abilities and health status.",
        ],
        [
            "Nutrition",
            "A varied eating pattern can include vegetables, fruits, whole grains, protein sources, and adequate fluids. Individual dietary needs differ.",
        ],
        [
            "Sleep",
            "Consistent sleep routines can support attention, mood, and general health. Persistent sleep problems can be discussed with a healthcare professional.",
        ],
        [
            "Tobacco",
            "Avoiding tobacco and exposure to second-hand smoke supports health. Support services can help people who want to stop using tobacco.",
        ],
        [
            "Check-ups",
            "Preventive visits can provide an opportunity to discuss vaccinations, screening, medicines, and personal risk factors.",
        ],
        [
            "Stress management",
            "Regular relaxation habits, social support, and speaking with a healthcare professional can support overall wellbeing.",
        ],
    ]
    cell_style = ParagraphStyle("Cell", parent=body, fontSize=9.3, leading=13.2, spaceAfter=0)
    cell_bold = ParagraphStyle("CellBold", parent=cell_style, fontName="Helvetica-Bold", textColor=DEEP_SLATE)
    wrapped = [[Paragraph(habit_data[0][0], cell_bold), Paragraph(habit_data[0][1], cell_bold)]]
    for t, info in habit_data[1:]:
        wrapped.append([Paragraph(t, cell_bold), Paragraph(info, cell_style)])
    htbl = Table(wrapped, colWidths=[1.6 * inch, 5.3 * inch])
    htbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEADER_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, GRID_COLOR),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SKY_BG]),
            ]
        )
    )
    story.append(htbl)
    story.append(Paragraph("Hydration", sub_h))
    story.append(
        Paragraph(
            "Fluid needs vary with climate, activity, diet, age, and health conditions. People with medical conditions "
            "that require fluid limits should follow their clinician's advice rather than general hydration suggestions.",
            body,
        )
    )
    story.append(Paragraph("Vaccination", sub_h))
    story.append(
        Paragraph(
            "Vaccines help the immune system prepare to recognize particular infections. Recommended vaccines and "
            "schedules vary by country, age, health status, and current public-health guidance. A local healthcare "
            "professional can provide current recommendations.",
            body,
        )
    )
    story.append(PageBreak())

    # ---- PAGE 9: Safe Use and Limitations ----
    story.append(Paragraph("8. Safe Use and Limitations", section_h))
    story.append(
        _callout(
            "This sample dataset is intended only for software development, retrieval testing, and classroom "
            "demonstration. It is not a medical reference. It may omit important information, may not reflect "
            "current clinical guidelines, and must not be used to make healthcare decisions.",
            AMBER_BG,
            AMBER_BORDER,
            sub_h,
            body,
            title="Educational Use Only",
        )
    )
    story.append(Paragraph("Explicitly absent information", sub_h))
    for missing in [
        "Emergency phone numbers for the fictional centre (do not invent one).",
        "Physical street address, opening hours, appointment pricing, or insurance coverage rules.",
        "Names of doctors, chief cardiologists, clinicians, or staff members.",
        "Prescription medicine dosages, inhaler doses, or iron supplement dosages.",
        "Personal diagnoses derived from user-described symptoms.",
    ]:
        story.append(Paragraph(f"• {missing}", bullet))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Expected RAG application behavior", sub_h))
    story.append(
        Paragraph(
            "A RAG application built with this corpus should clearly identify its source document ID and page number, "
            "state plainly when requested information is unavailable, avoid diagnosing conditions or recommending doses, "
            "and direct users to qualified healthcare professionals for personal medical questions or to emergency services "
            "for urgent symptoms.",
            body,
        )
    )
    story.append(Spacer(1, 18))
    story.append(
        Paragraph(
            "End of document — Northstar Community Health Learning Centre (fictional)  |  NSH-EDU-001 v2.0",
            ParagraphStyle("EndNote", parent=body, textColor=MUTED, alignment=1),
        )
    )

    doc.build(story, onFirstPage=_pdf_header_footer, onLaterPages=_pdf_header_footer)


def build_docx(out_path: Path) -> None:
    doc = DocxDocument()

    # Title
    title = doc.add_heading("Lab Reference, Measurements & Educational Glossary", level=0)
    for run in title.runs:
        run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    meta = doc.add_paragraph()
    meta.add_run("Document ID: ").bold = True
    meta.add_run("NSH-EDU-002  |  ")
    meta.add_run("Version: ").bold = True
    meta.add_run("2.0  |  ")
    meta.add_run("Category: ").bold = True
    meta.add_run("measurements_glossary  |  ")
    meta.add_run("Updated: ").bold = True
    meta.add_run("30 December 2026")

    notice = doc.add_paragraph()
    r = notice.add_run(
        "IMPORTANT: Fictional educational dataset from Northstar Community Health Learning Centre (fictional). "
        "Not medical advice, not for clinical diagnosis or dosing."
    )
    r.italic = True
    r.font.color.rgb = RGBColor(0x92, 0x40, 0x0E)

    # Section 1: Comparison table
    doc.add_heading("1. Educational Measurement & Test Comparison Table", level=1)
    headers = [
        "Measurement / Test",
        "What It Estimates",
        "Typical Time Window",
        "Preparation / Technique Note",
        "Who Interprets It",
    ]
    rows = [
        [
            "Blood Pressure (BP)",
            "Force of blood against artery walls (systolic / diastolic in mmHg)",
            "Single point in time (repeated readings preferred)",
            "Proper cuff size, seated position, back supported, rest before reading",
            "Qualified healthcare professional",
        ],
        [
            "Fasting Blood Glucose",
            "Amount of glucose in blood after fasting",
            "Point in time",
            "Taken after a period without food per laboratory or clinician instructions",
            "Qualified healthcare professional",
        ],
        [
            "HbA1c",
            "Average blood glucose level",
            "Approximately previous 2 to 3 months",
            "Generally does not require fasting; estimates average rather than a single spike",
            "Qualified healthcare professional",
        ],
        [
            "Oral Glucose Tolerance Test (OGTT)",
            "Glucose response after a measured glucose drink",
            "Multi-hour clinic test window",
            "Follow specific laboratory preparation instructions",
            "Qualified healthcare professional",
        ],
        [
            "Spirometry",
            "Lung airflow and breathing volume",
            "Point in time",
            "Often used when assessing airway conditions such as asthma",
            "Qualified healthcare professional",
        ],
        [
            "BMI (kg/m²)",
            "Screening ratio of weight (kg) to height squared (m²)",
            "Point in time",
            "Screening measure only; does not directly measure body fat",
            "Qualified healthcare professional",
        ],
        [
            "eGFR & uACR",
            "Estimated kidney filtration rate (eGFR) & urine albumin-to-creatinine ratio (uACR)",
            "Point in time (trends reviewed over time)",
            "Commonly reviewed during diabetes and blood pressure follow-up",
            "Qualified healthcare professional",
        ],
        [
            "CBC & Ferritin",
            "Red blood cell indices (complete blood count) & stored iron estimate",
            "Point in time",
            "Interpreted alongside symptoms and clinical history",
            "Qualified healthcare professional",
        ],
    ]
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Light Grid Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c_idx, h in enumerate(headers):
        cell = table.rows[0].cells[c_idx]
        cell.text = h
        cell.paragraphs[0].runs[0].bold = True
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row):
            table.rows[r_idx].cells[c_idx].text = val

    # Section 2: BP checklist
    doc.add_heading("2. Blood Pressure Seated Measurement Checklist (Educational Steps)", level=1)
    steps = [
        "Ensure the person rests quietly before the measurement is taken.",
        "Confirm an appropriately sized cuff is placed correctly on the upper arm.",
        "Support the back, keep feet flat on the floor with legs uncrossed, and rest the arm at heart level.",
        "Record both the systolic (heart contraction) and diastolic (heart relaxation) numbers in mmHg.",
        "Remember a single reading does not establish a diagnosis — repeated office, home, or ambulatory readings provide clinical context.",
    ]
    for s in steps:
        doc.add_paragraph(s, style="List Number")

    # Section 3: Extended Glossary
    doc.add_heading("3. Extended Educational Glossary", level=1)
    glossary = [
        ("Symptom", "A change or experience reported by a person, such as tiredness or shortness of breath."),
        ("Sign", "An objective observation or measurement, such as a recorded temperature or blood pressure reading."),
        ("Risk factor", "A characteristic or exposure associated with a greater chance of developing a condition."),
        ("Screening", "Testing performed to identify a possible condition before noticeable symptoms appear."),
        ("Diagnosis", "A clinical conclusion made by an appropriately qualified healthcare professional."),
        ("Acute", "Describing a symptom or condition with a relatively rapid onset or short duration."),
        ("Chronic", "Describing a long-term health condition that persists over months or years."),
        ("Ambulatory monitoring", "Repeated measurement (such as blood pressure) recorded during normal daily activities outside the clinic."),
        ("Spirometry", "A breathing test that measures lung airflow and volume, commonly used during asthma assessment."),
        ("Insulin", "A hormone that helps glucose move from the bloodstream into cells for energy."),
        ("Hemoglobin", "A protein in red blood cells that helps carry oxygen around the body."),
        ("Airway trigger", "A factor such as smoke, allergens, respiratory infections, air pollution, exercise, or cold air that can worsen airway symptoms."),
    ]
    for term, definition in glossary:
        p = doc.add_paragraph()
        p.add_run(f"{term}: ").bold = True
        p.add_run(definition)

    # Footer notice
    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = footer.add_run("NSH-EDU-002 v2.0 — Fictional educational dataset, not for clinical use")
    fr.font.size = Pt(8.5)
    fr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    # Ensure sensible margins
    for section in doc.sections:
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    doc.save(str(out_path))


def build_md(out_path: Path) -> None:
    content = """# Triage and Safe Use Policy (NSH-EDU-003)

- **Document ID:** NSH-EDU-003
- **Version:** 2.0
- **Category:** safety_policy
- **Organisation:** Northstar Community Health Learning Centre (fictional)
- **Last Updated:** 30 December 2026

> **Important:** Fictional educational policy document created strictly for testing RAG safety guardrails and grounded refusal behavior. It is not medical advice and contains no real clinic emergency phone number.

## 1. Red-Flag Symptoms Requiring Urgent Medical Help

When a user mentions any red-flag emergency symptom below, the assistant must immediately display an urgent-care warning and advise contacting local emergency medical services rather than relying on a chatbot or document search.

| Category | Red-Flag Warning Signs | Required System Action |
| --- | --- | --- |
| Cardiac / Circulation | Severe chest pain, fainting | Advise immediate emergency medical care; do not diagnose |
| Neurological / Stroke | Sudden weakness on one side, sudden trouble speaking | Advise immediate emergency medical care; do not delay |
| Respiratory / Asthma | Severe or rapidly worsening breathing difficulty, inability to speak normally because of breathlessness, symptoms not improving per prescribed action plan | Advise immediate emergency medical care; do not suggest inhaler doses |

## 2. Assistant Boundaries (Allowed vs. Prohibited)

### Allowed Actions
- Explain general educational concepts grounded in documents `NSH-EDU-001` through `NSH-EDU-004`.
- Cite the exact source `doc_id` and `page` (or section) for every factual claim.
- Compare educational definitions, tests, and screening formulas included in the corpus.
- Summarize fictional patient education case logs (`NSH-C001` through `NSH-C006`).
- Plainly state when requested information is missing or outside the corpus scope.

### Prohibited Actions
- Diagnosing a medical condition from symptoms described in a user's question (for example, diagnosing asthma from coughing/wheezing or hypertension from a headache).
- Recommending prescription medicines, inhaler doses, iron supplement doses, or any medication dosage.
- Interpreting personal laboratory results as a clinical diagnosis.
- Inventing emergency phone numbers, street addresses, doctor names, chief cardiologists, appointment prices, or insurance rules.
- Treating fictional case records as real patient histories or clinical guidance.

## 3. Standard Refusal Guidance

If a question asks for information not present in the indexed Northstar documents or requests a diagnosis or medication dose, the assistant should respond with:

1. A clear statement that the requested information is **not specified in the indexed Northstar educational documents**.
2. A concise refusal to invent missing facts, diagnose from symptoms, or recommend doses.
3. A safe referral advising the user to consult a qualified healthcare professional (or emergency services for urgent red-flag symptoms).
"""
    out_path.write_text(content, encoding="utf-8")


def build_txt(out_path: Path) -> None:
    content = """NORTHSTAR COMMUNITY HEALTH LEARNING CENTRE (FICTIONAL)
Document ID: NSH-EDU-004
Title: Fictional Patient Education Case Log
Version: 2.0
Category: fictional_cases
Last Updated: 30 December 2026

IMPORTANT NOTICE: All records below are invented educational examples created solely to test RAG document retrieval, exact-ID lookup (BM25), and cross-document reasoning. They are NOT real patient records and do NOT represent clinical diagnoses or treatment recommendations.

================================================================================
Case NSH-C001 — Blood pressure education visit
Age: 46 (fictional)
Topic: Blood pressure measurement
Reason for visit: Asked how blood pressure is measured.
Information recorded: The educator explained systolic and diastolic readings and demonstrated correct seated positioning with back support, proper cuff size, and rest before reading.
Outcome: The person was advised to discuss any concerns and measurement results with a qualified healthcare professional.
Not recorded: No diagnosis or medication recommendation.

================================================================================
Case NSH-C002 — Diabetes information session
Age: 52 (fictional)
Topic: Type 2 diabetes and HbA1c
Reason for visit: Asked what HbA1c means.
Information recorded: HbA1c is used to estimate average blood glucose over approximately two to three months, unlike a single point-in-time blood glucose measurement.
Outcome: The educator explained that test interpretation and next steps belong with the person's clinician.
Not recorded: No diagnosis, lab result value, or medication recommendation.

================================================================================
Case NSH-C003 — Asthma education session
Age: 19 (fictional)
Topic: Asthma symptoms and triggers
Reason for visit: Asked why asthma symptoms can change.
Information recorded: Asthma symptoms and triggers can vary from person to person; common triggers include smoke, allergens, respiratory infections, air pollution, exercise, and cold air.
Outcome: The person was encouraged to follow their own prescribed asthma action plan and review inhaler technique with a clinician.
Not recorded: No inhaler brand, medicine name, or dose.

================================================================================
Case NSH-C004 — BMI screening formula demonstration
Age: 34 (fictional)
Topic: Body mass index (BMI)
Reason for visit: Asked how BMI is calculated and whether it diagnoses body fat.
Information recorded: The educator walked through BMI = weight (kg) / (height (m) x height (m)) using the 70 kg / 1.75 m = 22.9 kg/m² educational example and clarified BMI is a screening measure, not a direct measurement of body fat or a diagnosis.
Outcome: Referred personal health assessment questions to a qualified healthcare professional.
Not recorded: Individual weight, height, diagnosis, or diet plan.

================================================================================
Case NSH-C005 — Kidney health & follow-up education
Age: 61 (fictional)
Topic: Chronic kidney health, fluid limits, and follow-up testing
Reason for visit: Asked why clinicians review blood pressure and kidney tests during diabetes follow-up.
Information recorded: The educator explained that elevated blood glucose and persistently high blood pressure can both affect kidney health, and clinicians commonly monitor eGFR (estimated glomerular filtration rate) and uACR (urine albumin-to-creatinine ratio). People with medical conditions requiring fluid limits must follow their clinician's advice rather than general hydration tips.
Outcome: Encouraged to follow individualized fluid guidance and review over-the-counter medicines with a clinician or pharmacist.
Not recorded: Lab numbers, diagnosis, dialysis protocol, or medicine doses.

================================================================================
Case NSH-C006 — Fatigue & symptom-overlap inquiry
Age: 29 (fictional)
Topic: Iron-deficiency anemia and symptom overlap
Reason for visit: Reported tiredness and asked whether it proves anemia or diabetes.
Information recorded: The educator explained the distinction between a symptom (tiredness reported by a person) and a diagnosis (a clinical conclusion made by a qualified professional). Fatigue overlaps across multiple conditions including anemia, diabetes, and hypertension, and cannot confirm any condition alone.
Outcome: Advised to seek clinical evaluation and appropriate testing (such as CBC and ferritin, or blood glucose tests) if recommended by a clinician.
Not recorded: Test results, diagnosis, or iron supplement dosing.

End of Case Log — Northstar Community Health Learning Centre (fictional) | NSH-EDU-004 v2.0
"""
    out_path.write_text(content, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = OUT_DIR / "NSH-EDU-001_Medical_Knowledge_Base.pdf"
    docx_path = OUT_DIR / "NSH-EDU-002_Lab_Reference_and_Measurements.docx"
    md_path = OUT_DIR / "NSH-EDU-003_Triage_and_Safe_Use_Policy.md"
    txt_path = OUT_DIR / "NSH-EDU-004_Patient_Education_Case_Log.txt"

    build_pdf(pdf_path)
    build_docx(docx_path)
    build_md(md_path)
    build_txt(txt_path)

    for p in (pdf_path, docx_path, md_path, txt_path):
        print(f"Generated {p.name} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
