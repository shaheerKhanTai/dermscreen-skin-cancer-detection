"""Fill Web_Technology_Project_Report_Template.docx -> DermScreen project report.

Rebuilds the body in the template's own style (Heading 1/2/3, Times New Roman
12pt body, bordered tables, centred italic captions) and embeds the diagrams
and screenshots from docs/report_assets/.

Run:  .venv/Scripts/python.exe docs/build_report.py
"""
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "Web_Technology_Project_Report_Template.docx"
OUT = ROOT / "DermScreen_Project_Report.docx"
ASSETS = ROOT / "docs" / "report_assets"
EDA = ROOT / "notebooks" / "eda_outputs"

doc = Document(TEMPLATE)
body = doc.element.body

# ------------------------------------------------------------------ helpers
def _is_cover_child(el):
    """Keep everything up to (and including) the cover's student table."""
    return True


def _remove_all_body():
    # keep the final sectPr, drop every other child
    sectPr = body.find(qn("w:sectPr"))
    for child in list(body):
        if child is not sectPr:
            body.remove(child)


def _add(el):
    sectPr = body.find(qn("w:sectPr"))
    if sectPr is not None:
        sectPr.addprevious(el)
    else:
        body.append(el)


def para(text="", style=None, bold=False, italic=False, size=None,
         align=None, space_before=None, space_after=None, color=None, keep_next=False):
    p = doc.add_paragraph(style=style)
    _add(p._p)  # python-docx already appended at end; move before sectPr if needed
    if align is not None:
        p.alignment = align
    if space_before is not None:
        p.paragraph_format.space_before = Pt(space_before)
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    if keep_next:
        p.paragraph_format.keep_with_next = True
    if text:
        r = p.add_run(text)
        r.bold = bold or None
        r.italic = italic or None
        if size:
            r.font.size = Pt(size)
        if color:
            from docx.shared import RGBColor
            r.font.color.rgb = RGBColor.from_string(color)
    return p


def rich(parts, style=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=None):
    """parts: list of (text, bold, italic) tuples -> one paragraph with mixed runs."""
    p = doc.add_paragraph(style=style)
    _add(p._p)
    if align is not None:
        p.alignment = align
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    for text, b, i in parts:
        r = p.add_run(text)
        r.bold = b or None
        r.italic = i or None
    return p


_numbering_counter = [100]


def _new_numbered_list():
    """Create a fresh decimal list (restarts at 1) based on abstractNum 1."""
    _numbering_counter[0] += 1
    num_id = _numbering_counter[0]
    numbering = doc.part.numbering_part.element
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), str(num_id))
    aid = OxmlElement("w:abstractNumId"); aid.set(qn("w:val"), "1"); num.append(aid)
    ov = OxmlElement("w:lvlOverride"); ov.set(qn("w:ilvl"), "0")
    so = OxmlElement("w:startOverride"); so.set(qn("w:val"), "1")
    ov.append(so); num.append(ov)
    numbering.append(num)
    return num_id


def bullet(text, bold_lead=None, numbered=False, num_id=None):
    p = doc.add_paragraph(style="List Paragraph")
    _add(p._p)
    pPr = p._p.get_or_add_pPr()
    numPr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl"); ilvl.set(qn("w:val"), "0"); numPr.append(ilvl)
    nid = OxmlElement("w:numId")
    if num_id is not None:
        nid.set(qn("w:val"), str(num_id))
    elif numbered:
        nid.set(qn("w:val"), str(_new_numbered_list()))
    else:
        nid.set(qn("w:val"), "2")   # template's bullet list
    numPr.append(nid)
    pPr.append(numPr)
    if bold_lead:
        r = p.add_run(bold_lead); r.bold = True
    p.add_run(text)
    return p


def h1(text):
    p = doc.add_paragraph(text, style="Heading 1")
    _add(p._p)
    return p


def h2(text):
    p = doc.add_paragraph(text, style="Heading 2")
    _add(p._p)
    return p


def h3(text):
    p = doc.add_paragraph(text, style="Heading 3")
    _add(p._p)
    return p


def caption(text):
    p = para(text, italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER,
             space_before=3, space_after=12)
    return p


def image(path, width_in=6.0):
    p = doc.add_paragraph()
    _add(p._p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(path), width=Inches(width_in))
    return p


def _set_table_borders(t, sz="4", color="808080"):
    """Apply single borders to a table via raw XML (template has no Table Grid style)."""
    tblPr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), sz)
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), color)
        borders.append(e)
    tblPr.append(borders)


def _shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def _set_cell_text(cell, text, bold=False, size=10.5, align=None):
    cell.text = ""
    p = cell.paragraphs[0]
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.space_before = Pt(2)
    # allow multi-line cells via '\n'
    for k, line in enumerate(str(text).split("\n")):
        if k:
            p.add_run().add_break()
        r = p.add_run(line)
        r.bold = bold or None
        r.font.size = Pt(size)


def table(headers, rows, widths=None, header_fill="0F766E", font_size=10.5, first_col_bold=False):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    _add(t._tbl)
    _set_table_borders(t)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    # header
    for j, htext in enumerate(headers):
        c = t.rows[0].cells[j]
        _set_cell_text(c, htext, bold=True, size=font_size)
        _shade(c, header_fill)
        for r in c.paragraphs[0].runs:
            r.font.color.rgb = __import__("docx").shared.RGBColor.from_string("FFFFFF")
    # body
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.rows[i + 1].cells[j]
            _set_cell_text(c, val, bold=(first_col_bold and j == 0), size=font_size)
            if i % 2 == 1:
                _shade(c, "F1F5F9")
    if widths:
        for j, w in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Inches(w)
    return t


def code_block(lines, size=9.5):
    """Monospace code block in a single-cell bordered table."""
    t = doc.add_table(rows=1, cols=1)
    _add(t._tbl)
    _set_table_borders(t, color="CBD5E1")
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.rows[0].cells[0]
    _shade(c, "F8FAFC")
    c.text = ""
    p = c.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    for k, line in enumerate(lines):
        if k:
            p.add_run().add_break()
        r = p.add_run(line)
        r.font.name = "Consolas"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        r.font.size = Pt(size)
    return t


def spacer(pts=6):
    p = doc.add_paragraph()
    _add(p._p)
    p.paragraph_format.space_after = Pt(pts)
    return p


def page_break():
    from docx.enum.text import WD_BREAK
    p = doc.add_paragraph()
    _add(p._p)
    p.add_run().add_break(WD_BREAK.PAGE)
    return p


# ---------------------------------------------------------------- rebuild
_remove_all_body()
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL

# ============================ COVER ============================
para("UNIVERSITY OF LAYYAH", bold=True, size=20, align=AL.CENTER, space_after=2)
para("Department of Information Technology", size=14, align=AL.CENTER, space_after=24)
para("PROJECT REPORT", bold=True, size=18, align=AL.CENTER, space_after=6)
para("DermScreen: An Explainable Web-Based Skin Lesion Classification System "
     "using Deep Learning", bold=True, size=16, align=AL.CENTER, space_after=18)
para("Course: Web Technology (IT-603)", size=13, align=AL.CENTER, space_after=4)
para("Program and Semester: BSIT, 5th Semester", size=13, align=AL.CENTER, space_after=24)
para("Submitted by:", bold=True, size=13, align=AL.CENTER, space_after=4)
table(["Student Name", "Roll Number"],
      [["[Name 1]", "[Roll No.]"], ["[Name 2]", "[Roll No.]"], ["[Name 3]", "[Roll No.]"]],
      widths=[3.2, 2.2], font_size=11.5)
spacer(10)
para("Submitted to:", bold=True, size=13, align=AL.CENTER, space_after=2)
para("[Instructor Name]", size=13, align=AL.CENTER, space_after=2)
para("[Designation]", size=13, align=AL.CENTER, space_after=18)
para("Date of submission: [Month, Year]", size=13, align=AL.CENTER)

# ============================ DECLARATION ============================
p = para("Declaration", bold=True, size=16, align=AL.CENTER, space_after=14)
p.paragraph_format.page_break_before = True
para('We declare that this project report titled "DermScreen: An Explainable Web-Based Skin '
     'Lesion Classification System using Deep Learning" is our own work. It has not been '
     'submitted anywhere else for any other course or degree. All sources of information, text, '
     'images, and code used from other work have been properly cited and acknowledged.')
spacer(18)
for n in range(1, 4):
    para(f"Student Name: [Name {n}]          Roll No.: [Roll No.]          "
         f"Signature: ______________", space_after=10)
para("Date: [Date]", space_before=8)

# ============================ ABSTRACT ============================
p = para("Abstract", bold=True, size=16, align=AL.CENTER, space_after=14)
p.paragraph_format.page_break_before = True
para(
    "Skin cancer is among the most common cancers worldwide, and early detection of "
    "malignant lesions greatly improves outcomes. Yet access to specialist dermatology is "
    "limited, and most student image-classification projects stop at a notebook that reports "
    "optimistic accuracy on leaked data. This project, DermScreen, is a full-stack, research-oriented "
    "web application that classifies skin lesions into the seven HAM10000 diagnostic categories "
    "using deep learning. A transfer-learning model based on an ImageNet-pretrained EfficientNet-B0 "
    "is trained on lesion-disjoint, class-stratified splits of the HAM10000 dataset. The system is "
    "built as three cooperating layers: a browser frontend (HTML, Tailwind CSS, vanilla JavaScript and "
    "Chart.js), an Express (Node.js) REST API secured with JWT authentication, bcrypt password hashing "
    "and Zod validation, a PostgreSQL database, and an internal FastAPI/PyTorch inference service. "
    "Rather than returning a single verdict, the application reports all seven class probabilities, "
    "a temperature-calibrated confidence, a combined malignant-risk flag, a Grad-CAM heatmap that "
    "shows where the model looked, and an explicit abstention (“see a dermatologist”) when it is "
    "unsure. On the held-out test split the current checkpoint reaches a macro-F1 of 0.401, a "
    "macro ROC-AUC of 0.862 and a malignant-as-a-group recall of 75.7%, and every metric is shown "
    "honestly on a public performance dashboard. The result is an explainable, safety-first "
    "decision-support prototype — not a medical device — that demonstrates good web-engineering "
    "practice and responsible machine learning."
)
spacer(8)
rich([("Keywords: ", True, False),
      ("skin lesion classification, HAM10000, deep learning, EfficientNet, Grad-CAM, "
       "transfer learning, full-stack web application, Node.js, Express, PostgreSQL, FastAPI, PyTorch",
       False, False)])

# ============================ TABLE OF CONTENTS ============================
p = para("Table of Contents", bold=True, size=16, align=AL.CENTER, space_after=12)
p.paragraph_format.page_break_before = True
toc = [
    ("Chapter 1: Introduction", 0), ("1.1 Background", 1), ("1.2 Problem Statement", 1),
    ("1.3 Objectives", 1), ("1.4 Scope", 1), ("1.5 Significance of the Project", 1),
    ("Chapter 2: Review of Existing Systems", 0), ("2.1 Similar Systems", 1),
    ("2.2 Comparison", 1), ("2.3 Gap Identified", 1),
    ("Chapter 3: Requirements Analysis", 0), ("3.1 Users and Stakeholders", 1),
    ("3.2 Functional Requirements", 1), ("3.3 Non-Functional Requirements", 1),
    ("3.4 Use Case Diagram", 1), ("3.5 Assumptions and Constraints", 1),
    ("3.6 Software and Hardware Requirements", 1),
    ("Chapter 4: System Design", 0), ("4.1 System Architecture", 1),
    ("4.2 Technology Stack", 1), ("4.3 Flowchart / Data Flow", 1), ("4.4 Interface Design", 1),
    ("Chapter 5: Implementation", 0), ("5.1 Development Environment", 1),
    ("5.2 Project Folder Structure", 1), ("5.3 Frontend", 1), ("5.4 Backend", 1),
    ("5.5 Database Connection and Models", 1), ("5.6 Main Features", 1),
    ("5.7 Security Measures", 1), ("5.8 Challenges Faced and Solutions", 1),
    ("Chapter 6: Deployment", 0), ("6.1 Hosting Platform and Live Link", 1),
    ("6.2 Deployment Steps", 1),
    ("Chapter 7: Conclusion and Future Work", 0), ("7.1 Conclusion", 1),
    ("7.2 Limitations", 1), ("7.3 Future Enhancements", 1),
    ("References", 0), ("Appendix A: User Manual", 0),
    ("Appendix B: Source Code Link", 0), ("Appendix C: Team Contribution", 0),
]
for text, lvl in toc:
    p = para(("      " if lvl else "") + text, bold=(lvl == 0), size=12 if lvl == 0 else 11.5,
             space_after=2, align=AL.LEFT)

# ============================ CHAPTER 1 ============================
h1("Chapter 1: Introduction")
h2("1.1 Background")
para(
    "Skin lesions are abnormal growths on the skin, and the most dangerous of them — melanoma — "
    "is highly curable when found early but lethal when found late. Dermatologists examine a lesion "
    "using visual cues such as asymmetry, irregular border, colour variation and diameter, often with a "
    "dermatoscope. Deep convolutional neural networks have been shown to classify dermatoscopic images "
    "of skin lesions with accuracy comparable to dermatologists, and the public HAM10000 dataset "
    "(“Human Against Machine with 10,000 training images”) has become the standard benchmark for "
    "this task. At the same time, the web is the natural delivery platform for such a tool: a patient or "
    "clinician uploads a photograph in a browser and receives an instant, interpretable result."
)
para(
    "This project therefore sits at the intersection of web technology and applied machine learning. "
    "It builds a complete, deployable web application — DermScreen — that exposes a deep-learning "
    "skin-lesion classifier through a secure, user-facing interface rather than a bare script."
)
h2("1.2 Problem Statement")
para(
    "Existing student and open-source HAM10000 projects typically end at a Jupyter notebook that "
    "reports a single accuracy number. Two problems recur. First, many of them split the data by image "
    "instead of by patient lesion, so the same lesion appears in both training and test sets and the "
    "reported accuracy is artificially inflated. Second, they return a single label with no confidence, "
    "no explanation and no indication of when the model should not be trusted — which is exactly what "
    "matters for a health-related tool."
)
para(
    "There is a need for a skin-lesion classifier that is (a) evaluated honestly on leakage-free data, "
    "(b) explainable and calibrated, (c) able to abstain and refer to a clinician when uncertain, and "
    "(d) delivered as a real, secure, database-backed web application with user accounts and history."
)
h2("1.3 Objectives")
_objective_list = _new_numbered_list()
for _obj in [
    "To acquire and audit the HAM10000 dataset, identify missing or corrupt images, and build "
    "lesion-disjoint, class-stratified train/validation/test splits that prevent data leakage.",
    "To train a deep-learning classifier (transfer learning from ImageNet-pretrained EfficientNet-B0) "
    "that handles severe class imbalance and predicts the seven HAM10000 diagnostic classes.",
    "To evaluate the model honestly using macro-F1, per-class recall, specificity, ROC-AUC and "
    "malignant-as-a-group recall, with temperature-calibrated confidence.",
    "To provide explainability (Grad-CAM) and safety features (malignant-risk flag and abstention) "
    "so the system behaves as decision support rather than an opaque verdict.",
    "To design and implement a full-stack web application — responsive frontend, secure Express "
    "REST API, PostgreSQL database and a FastAPI/PyTorch inference service — with user accounts, "
    "prediction history and a live performance dashboard.",
]:
    bullet(_obj, num_id=_objective_list)
h2("1.4 Scope")
para(
    "The system allows a visitor to browse the home, dataset, about and performance pages; a "
    "registered user to upload a skin-lesion image and receive a seven-class prediction with "
    "confidence, a malignant-risk flag, an abstention message and a Grad-CAM heatmap; and any user to "
    "review their own prediction history and statistics. Model performance is shown on a dashboard "
    "backed by real stored metrics. The system does not store the uploaded images (only derived "
    "scores), does not provide a medical diagnosis, and is not clinically validated. It classifies "
    "dermatoscopic HAM10000 images and is not guaranteed to generalise to arbitrary smartphone photos "
    "or darker skin tones."
)
h2("1.5 Significance of the Project")
para(
    "Patients, students, and clinicians benefit from a transparent, accessible screening aid that "
    "explains itself and knows its limits. From an academic perspective, the project demonstrates "
    "end-to-end engineering: data integrity auditing, reproducible machine learning, responsible AI "
    "practices (leakage-free evaluation, calibration, abstention, explainability), and a production-style "
    "three-tier web architecture with authentication, validation, security hardening and a relational "
    "database. It is a reusable template for turning any machine-learning model into an honest, "
    "usable web product."
)

# ============================ CHAPTER 2 ============================
h1("Chapter 2: Review of Existing Systems")
h2("2.1 Similar Systems")
para(
    "Several existing tools and research efforts are related to this project:"
)
bullet(" ISIC Archive (International Skin Imaging Collaboration). A large public archive of "
       "dermatoscopic images (including HAM10000) with search and annotation tools. It is a dataset "
       "and research portal, not an end-user classification web app.",
       bold_lead="ISIC Archive.")
bullet(" DermNet NZ. A well-known dermatology reference website with photographs and descriptions of "
       "skin conditions. It is an encyclopaedia, not an automated classifier.",
       bold_lead="DermNet NZ.")
bullet(" Google / academic melanoma classifiers. Research models (and some commercial tools such as "
       "skin-analysis features in consumer apps) that classify lesions, but typically as closed "
       "research demos or black boxes without public code, leakage-free evaluation, or explanation.",
       bold_lead="AI skin-analysis tools.")
bullet(" Typical HAM10000 student projects on GitHub. Many notebooks train a CNN on HAM10000 and "
       "report accuracy, but most split by image (leakage), omit calibration/explainability, and are "
       "not delivered as a web application.",
       bold_lead="Open-source HAM10000 notebooks.")

h2("2.2 Comparison")
caption("Table 2.1: Comparison of existing systems and the proposed system")
table(
    ["Feature", "ISIC Archive", "DermNet NZ", "Typical HAM10000 notebook", "Our Project (DermScreen)"],
    [
        ["Purpose", "Dataset archive / research portal", "Dermatology reference", "Model training demo",
         "End-to-end screening web app"],
        ["Automated prediction", "No", "No", "Yes (notebook only)", "Yes (web UI + API)"],
        ["Leakage-free evaluation", "N/A", "N/A", "Rarely", "Yes — lesion-disjoint splits"],
        ["Explainability (heatmap)", "No", "No", "Rarely", "Yes — Grad-CAM"],
        ["Confidence calibration", "N/A", "N/A", "No", "Yes — temperature scaling"],
        ["Abstention when unsure", "N/A", "N/A", "No", "Yes — confidence threshold"],
        ["User accounts & history", "No", "No", "No", "Yes — JWT + PostgreSQL"],
        ["Live metrics dashboard", "No", "No", "No", "Yes — from stored metrics"],
    ],
    widths=[1.35, 1.05, 0.95, 1.25, 1.5], font_size=9.5,
)

h2("2.3 Gap Identified")
para(
    "The gap is not the classifier itself — deep learning on HAM10000 is well studied — but the "
    "combination of honest evaluation, explainability and safety features, delivered as a real web "
    "application. Existing systems are either reference archives without prediction, or black-box "
    "classifiers without explanation, calibration, abstention or a secure, database-backed user "
    "interface. DermScreen fills this gap by pairing a leakage-free, calibrated, explainable model "
    "with a complete, secure full-stack web application and a public dashboard that shows real, "
    "unflattering numbers rather than cherry-picked accuracy."
)

# ============================ CHAPTER 3 ============================
h1("Chapter 3: Requirements Analysis")
h2("3.1 Users and Stakeholders")
caption("Table 3.1: System users")
table(
    ["User Type", "Description"],
    [
        ["Visitor", "Unauthenticated user who can view the home, dataset, about and model-performance "
                    "pages and create an account."],
        ["Registered User", "Signed-in user who can upload a lesion image for analysis, see the "
                            "prediction, confidence, Grad-CAM heatmap and urgency message, and review "
                            "their own prediction history and statistics."],
        ["Instructor / Evaluator", "Reviews the system, its architecture, its honest metrics dashboard "
                                   "and its security measures."],
        ["System Administrator", "Maintains the database and model versions and can register a new "
                                 "trained model and its metrics."],
    ],
    widths=[1.5, 5.0],
)

h2("3.2 Functional Requirements")
caption("Table 3.2: Functional requirements")
table(
    ["ID", "Requirement", "Priority"],
    [
        ["FR-1", "The system shall allow a visitor to register an account with an email and password "
                 "(minimum 8 characters).", "High"],
        ["FR-2", "The system shall authenticate users and issue a signed JWT used to protect private "
                 "endpoints.", "High"],
        ["FR-3", "The system shall allow a signed-in user to upload one image (JPEG/PNG/WEBP/BMP, "
                 "maximum 10 MB) for analysis.", "High"],
        ["FR-4", "The system shall return seven class probabilities, a predicted class, a calibrated "
                 "confidence, a malignant-risk flag and an urgency level.", "High"],
        ["FR-5", "The system shall abstain and advise seeing a dermatologist when its confidence is "
                 "below the threshold.", "High"],
        ["FR-6", "The system shall generate a Grad-CAM heatmap showing the regions that influenced the "
                 "prediction.", "Medium"],
        ["FR-7", "The system shall store each prediction (scores only, not the image) against the user "
                 "and provide paginated history and per-user statistics.", "Medium"],
        ["FR-8", "The system shall display real model evaluation metrics (macro-F1, per-class recall, "
                 "confusion matrix, ROC-AUC) on a performance dashboard.", "Medium"],
        ["FR-9", "The system shall expose health endpoints that report the status of the API, database "
                 "and inference service.", "Low"],
    ],
    widths=[0.6, 4.8, 1.1], font_size=10,
)

h2("3.3 Non-Functional Requirements")
caption("Table 3.3: Non-functional requirements")
table(
    ["ID", "Category", "Requirement"],
    [
        ["NFR-1", "Security", "Passwords shall be hashed with bcrypt; all SQL shall be parameterised; "
                               "secrets shall live in environment variables; input shall be validated with "
                               "Zod; security headers and rate limiting shall be enabled."],
        ["NFR-2", "Performance", "The inference service shall load the model once at startup; the API "
                                 "shall call it with a hard timeout; images shall be capped at 10 MB."],
        ["NFR-3", "Usability", "The interface shall show a medical disclaimer, an urgency banner and "
                               "plain-language explanations of every result."],
        ["NFR-4", "Responsiveness", "Pages shall be responsive and usable on desktop and mobile screens "
                                    "(Tailwind CSS utility layout)."],
        ["NFR-5", "Browser compatibility", "The frontend shall work in modern Chromium, Firefox and "
                                           "Edge browsers."],
        ["NFR-6", "Privacy", "Uploaded images shall not be persisted; only derived scores shall be "
                             "stored."],
        ["NFR-7", "Maintainability", "The ML package shall share one configuration for class order, "
                                     "image size and normalisation between training and inference."],
    ],
    widths=[0.6, 1.2, 4.7], font_size=10,
)

h2("3.4 Use Case Diagram")
image(ASSETS / "fig_use_case.png", width_in=6.3)
caption("Figure 3.1: Use case diagram")
para(
    "The main actors are the Visitor, the Registered User and the Instructor/Evaluator. A Visitor can "
    "register, sign in and browse the public pages. A Registered User can additionally analyze a "
    "skin-lesion image (which includes viewing a Grad-CAM explanation) and view their prediction "
    "history and statistics. The Instructor/Evaluator can view the performance dashboard and check the "
    "system health status."
)

h2("3.5 Assumptions and Constraints")
bullet("A PostgreSQL server, a Python environment with PyTorch, and Node.js 20+ are available to run "
       "the system.")
bullet("The dataset is HAM10000; the classifier is trained only on the images that are actually "
       "present on disk (9,086 of the 10,015 metadata records; 929 images were missing/corrupt).")
bullet("The system is a research and educational prototype and is not a medical device; it does not "
       "diagnose and must not replace a dermatologist.")
bullet("An internet connection is required for the Tailwind CSS and Chart.js CDNs used by the frontend.")
bullet("The current checkpoint was trained on a CPU; full fine-tuning on a GPU is the path to better "
       "accuracy.")

h2("3.6 Software and Hardware Requirements")
caption("Table 3.4: Software and hardware requirements")
table(
    ["Item", "Specification"],
    [
        ["Operating system", "Windows 11 (64-bit); portable to Linux/macOS"],
        ["Processor", "Intel Core i7-1355U (10 cores / 12 threads) — development and CPU training"],
        ["RAM", "8 GB minimum (16 GB recommended)"],
        ["Web browser", "Google Chrome / Microsoft Edge / Mozilla Firefox (modern versions)"],
        ["Node.js version", "Node.js 20 LTS or newer (v24 tested)"],
        ["Database", "PostgreSQL 14 or newer (v18 tested)"],
        ["Python environment", "Python 3.14 with PyTorch 2.15, torchvision, FastAPI, Uvicorn, scikit-learn, "
                               "pandas, Pillow"],
        ["Code editor", "Visual Studio Code"],
    ],
    widths=[1.6, 4.9], font_size=10.5,
)

# ============================ CHAPTER 4 ============================
h1("Chapter 4: System Design")
h2("4.1 System Architecture")
image(ASSETS / "fig_architecture.png", width_in=6.3)
caption("Figure 4.1: System architecture")
para(
    "The system uses a three-tier architecture. The browser (HTML, Tailwind CSS, vanilla JavaScript and "
    "Chart.js) communicates only with the Express API on the same origin, so there is no cross-origin "
    "complexity. The Express API (Node.js) handles authentication, uploads, validation, rate limiting "
    "and static file serving, and talks to PostgreSQL using parameterised SQL. When a prediction is "
    "requested, Express forwards the image bytes to an internal FastAPI inference service written in "
    "Python and PyTorch, which loads the trained EfficientNet-B0 checkpoint once at startup and returns "
    "the class probabilities, urgency and Grad-CAM heatmap. The Python service is bound to localhost and "
    "is never exposed directly to the browser. Only the derived scores are stored in the database; the "
    "uploaded image is never persisted."
)
h2("4.2 Technology Stack")
caption("Table 4.1: Technology stack")
table(
    ["Layer", "Technology", "Why it was chosen"],
    [
        ["Frontend", "HTML5, Tailwind CSS, vanilla JavaScript, Chart.js",
         "Lightweight, no build step, responsive UI and charts"],
        ["Backend API", "Node.js, Express, Zod, Multer, helmet, express-rate-limit",
         "Mature ecosystem for HTTP, validation, uploads and security"],
        ["Database", "PostgreSQL (pg driver, versioned SQL migrations)",
         "Relational integrity, JSONB for scores, partial unique index for the active model"],
        ["ML service", "Python, PyTorch, torchvision, FastAPI, Uvicorn",
         "The ML ecosystem lives in Python; FastAPI is fast and async"],
        ["Model", "EfficientNet-B0 (ImageNet-pretrained), transfer learning",
         "Strong accuracy-per-parameter, CPU-friendly, small checkpoint"],
        ["Explainability", "Grad-CAM",
         "Shows which image regions influenced the prediction"],
        ["Security", "JWT, bcrypt (12 rounds), parameterised SQL, Zod, helmet, rate limiting",
         "Authentication, hashing, injection and abuse protection"],
        ["Hosting", "Local three-process stack (Express + FastAPI + PostgreSQL); cloud deployment planned",
         "Simple to run and reproduce; production hardening documented"],
    ],
    widths=[1.05, 2.1, 3.35], font_size=9.8,
)
h2("4.3 Flowchart / Data Flow")
image(ASSETS / "fig_flowchart.png", width_in=5.9)
caption("Figure 4.2: Flowchart of the prediction request")
para(
    "The flowchart traces one prediction. The user selects an image; the frontend checks the MIME type "
    "and size; the browser posts the image as multipart form data with the JWT. Express verifies the "
    "token, buffers the upload in memory and validates it. The ML client forwards the bytes to the "
    "FastAPI service, which decodes and validates the image by content, preprocesses it (224×224, "
    "ImageNet normalisation), runs EfficientNet-B0, applies temperature-scaled softmax, decides the "
    "urgency level and generates a Grad-CAM heatmap. Express stores the derived scores in PostgreSQL "
    "(never the image) and returns the full result, which the UI renders as a class, confidence, "
    "urgency banner, probability chart and heatmap."
)
h2("4.4 Interface Design")
image(ASSETS / "fig_sitemap.png", width_in=6.0)
caption("Figure 4.3: Sitemap / wireframes")
para(
    "The site has public pages (Home, Performance dashboard, Dataset, About), account pages (Sign in, "
    "Create account) and authenticated pages (Analyze, History). All pages share the same top navigation "
    "rendered by common.js. The Analyze page is the core interaction: a drag-and-drop upload area, an "
    "option to show the Grad-CAM explanation, and a results panel with the predicted class, confidence, "
    "urgency badge, a horizontal probability chart and the heatmap."
)

# ============================ CHAPTER 5 ============================
h1("Chapter 5: Implementation")
h2("5.1 Development Environment")
para("The project was developed on Windows 11 using Visual Studio Code. The main tools and versions are:")
bullet("Python 3.14 virtual environment with PyTorch 2.15 (CPU), torchvision 0.29, FastAPI, Uvicorn, "
       "scikit-learn 1.9, pandas 3.1, Pillow 13 and matplotlib.")
bullet("Node.js v24 with Express 4, Zod, Multer 2, helmet, express-rate-limit, bcryptjs, jsonwebtoken "
       "and pg.")
bullet("PostgreSQL 18, with schema applied through a versioned SQL migration (npm run migrate).")
bullet("Jupyter / nbconvert for the exploratory-data-analysis notebook and a Colab GPU notebook for "
       "full fine-tuning.")
para(
    "Setup steps: create the Python virtual environment and install app/requirements.txt; run "
    "npm install in backend/; copy .env.example to .env and set JWT_SECRET and the PostgreSQL "
    "credentials; create the database and run npm run migrate; start the FastAPI inference service "
    "(app\\run_service.bat) and then the Express API (npm start)."
)
h2("5.2 Project Folder Structure")
code_block([
    "skin-cancer-classifier/",
    "  ml/                     Python ML package (data, models, training, evaluation, inference)",
    "    config.py             canonical class order, image size, paths (shared train/inference)",
    "    data.py               datasets, transforms, class weights from splits.csv",
    "    model.py              EfficientNet-B0 / ResNet50 factory + checkpoint I/O",
    "    losses.py             weighted cross-entropy and focal loss",
    "    train.py              training loop (AdamW, cosine LR, early stopping, calibration)",
    "    evaluate.py           metrics + temperature scaling",
    "    predict.py            Predictor: preprocessing, temperature softmax, Grad-CAM, urgency",
    "    integrity.py          dataset integrity audit -> integrity_report.json",
    "    models/               checkpoints (*.pt) and metrics/config JSON",
    "  app/",
    "    service.py            FastAPI inference service (loads model once, /predict, /gradcam)",
    "    requirements.txt      Python dependencies",
    "    run_service.bat       starts the inference service on 127.0.0.1:8000",
    "  backend/",
    "    src/app.js            Express app: middleware + routes",
    "    src/server.js         HTTP listener",
    "    src/config.js         environment configuration",
    "    src/routes/           authRoutes, predictionRoutes, healthRoutes",
    "    src/services/         authService, predictionService, mlClient",
    "    src/middleware/       auth (JWT), upload (Multer), error handling, static frontend",
    "    src/db/               pg pool + migrations/001_init.sql",
    "    public/               HTML pages + js/common.js (Tailwind + Chart.js frontend)",
    "    scripts/              create_db.js, register_model.js, e2e_test.js",
    "  datasets/               HAM10000 metadata, raw images, processed splits (gitignored)",
    "  notebooks/              01_eda.ipynb, train_gpu_colab.ipynb, eda_outputs/",
    "  docs/                   ARCHITECTURE.md, report_assets/ (diagrams, screenshots)",
], size=8.6)

h2("5.3 Frontend")
para(
    "The frontend is a set of static HTML pages enhanced with Tailwind CSS for layout and vanilla "
    "JavaScript (ES modules) for logic. A shared module, common.js, provides the API wrapper that adds "
    "the JSON headers and the Bearer token, the authentication helpers (storing the token and user in "
    "localStorage), the shared navigation bar and the urgency badge renderer. The Analyze page performs "
    "client-side validation (image type and 10 MB limit), builds a FormData upload, calls the API and "
    "renders the result with a Chart.js horizontal bar chart and the Grad-CAM image."
)
code_block([
    "// backend/public/js/common.js  (API wrapper with auth header)",
    "export async function api(path, { method = 'GET', body, isForm = false } = {}) {",
    "  const h = {};",
    "  if (auth.token) h['Authorization'] = `Bearer ${auth.token}`;",
    "  if (!isForm && body) h['Content-Type'] = 'application/json';",
    "  const res = await fetch(`/api${path}`, {",
    "    method, headers: h,",
    "    body: isForm ? body : body ? JSON.stringify(body) : undefined,",
    "  });",
    "  const data = await res.json();",
    "  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);",
    "  return data;",
    "}",
], size=8.8)
code_block([
    "// backend/public/predict.html  (upload + analyze)",
    "const fd = new FormData();",
    "fd.append('image', selectedFile);",
    "fd.append('explain', $('explain').checked ? 'true' : 'false');",
    "const r = await api('/predictions', { method: 'POST', body: fd, isForm: true });",
    "render(r);   // shows class, confidence, urgency badge, chart and Grad-CAM",
], size=8.8)
image(ASSETS / "page_index.png", width_in=6.0)
caption("Figure 5.1: Home page of DermScreen")
image(ASSETS / "page_predict_result.png", width_in=6.0)
caption("Figure 5.2: Analyze page showing a prediction, probability chart and Grad-CAM heatmap")
image(ASSETS / "page_login.png", width_in=5.4)
caption("Figure 5.3: Sign-in page (JWT authentication)")

h2("5.4 Backend")
para(
    "The Express backend is organised into routes, services, middleware and a database layer. "
    "middleware/auth.js verifies the JWT and attaches the user to the request; middleware/upload.js "
    "uses Multer with memory storage (no image is written to disk) and a 10 MB limit; "
    "middleware/error.js converts Zod, Multer and application errors into safe HTTP responses. The "
    "prediction route requires authentication, accepts one image, calls the prediction service, which "
    "forwards the bytes to the FastAPI service and stores the derived scores in PostgreSQL."
)
code_block([
    "// backend/src/routes/predictionRoutes.js",
    "router.post('/', requireAuth, singleImage, asyncHandler(async (req, res) => {",
    "  if (!req.file) throw badRequest('No image uploaded (field name must be \"image\")');",
    "  const explain = req.body?.explain !== 'false';",
    "  const result = await predictionService.createPrediction({",
    "    userId: req.user.id, buffer: req.file.buffer,",
    "    filename: req.file.originalname, mimetype: req.file.mimetype, explain,",
    "  });",
    "  res.status(201).json(result);",
    "}));",
], size=8.8)
code_block([
    "// backend/src/services/authService.js  (registration with bcrypt hashing)",
    "const passwordHash = await bcrypt.hash(password, 12);",
    "const { rows } = await query(",
    "  `INSERT INTO users (email, password_hash, display_name) VALUES ($1, $2, $3)",
    "   RETURNING id, email, display_name, role`,",
    "  [email.toLowerCase(), passwordHash, displayName || null]);",
    "return { user: publicUser(rows[0]), token: signToken(rows[0]) };",
], size=8.8)
code_block([
    "// app/service.py  (FastAPI: model loaded once in a lifespan handler)",
    "@asynccontextmanager",
    "async def lifespan(_app: FastAPI):",
    "    ckpt = os.environ.get('SKIN_MODEL_CHECKPOINT', 'ml/models/efficientnet_b0.pt')",
    "    _state['predictor'] = Predictor(checkpoint=ckpt, device=os.environ.get('SKIN_DEVICE', 'cpu'))",
    "    yield",
    "    _state.clear()",
], size=8.8)
para(
    "The ML side shares one configuration (ml/config.py) for class order, image size and "
    "normalisation so that training and inference always agree. The Predictor loads a checkpoint, "
    "preprocesses the image with the same evaluation transforms, applies temperature-scaled softmax, "
    "computes the urgency/abstention decision and, when requested, produces a Grad-CAM overlay "
    "returned as a base64 PNG."
)
h2("5.5 Database Connection and Models")
para(
    "The backend connects to PostgreSQL through a connection pool (src/db/pool.js) that prefers a "
    "single DATABASE_URL and falls back to discrete PG* variables. All queries are parameterised. The "
    "schema is defined in a versioned migration (src/db/migrations/001_init.sql) with three tables: "
    "users, model_versions and predictions. A partial unique index guarantees at most one active model "
    "version at a time, and a composite index on (user_id, created_at) makes history queries fast."
)
code_block([
    "-- src/db/migrations/001_init.sql (excerpt)",
    "CREATE TABLE users (",
    "  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),",
    "  email text NOT NULL UNIQUE,",
    "  password_hash text NOT NULL,",
    "  display_name text,",
    "  role text NOT NULL DEFAULT 'user' CHECK (role IN ('user','admin')),",
    "  created_at timestamptz NOT NULL DEFAULT now());",
    "",
    "CREATE TABLE predictions (",
    "  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),",
    "  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,",
    "  top_class text NOT NULL,",
    "  confidence double precision NOT NULL CHECK (confidence BETWEEN 0 AND 1),",
    "  malignant_prob double precision NOT NULL CHECK (malignant_prob BETWEEN 0 AND 1),",
    "  urgency text NOT NULL CHECK (urgency IN ('malignant-suspected','uncertain','likely-benign')),",
    "  abstained boolean NOT NULL DEFAULT false,",
    "  scores jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now());",
    "-- the image itself is never stored",
], size=8.5)
para(
    "Model versions and their metrics are registered in model_versions (with metrics stored as JSONB) "
    "by scripts/register_model.js, so the performance dashboard is driven by the same numbers the "
    "training pipeline produced."
)
h2("5.6 Main Features")
bullet(" Visitors can browse the home page, the dataset page (class distribution and integrity "
       "snapshot), the about page and the live model-performance dashboard.",
       bold_lead="Public pages.")
bullet(" Users create an account and sign in; passwords are hashed with bcrypt and a signed JWT "
       "protects private endpoints.",
       bold_lead="Account management.")
bullet(" A signed-in user uploads a lesion image and receives the seven class probabilities, a "
       "predicted class, a temperature-calibrated confidence, a combined malignant-risk probability, an "
       "urgency banner, a probability chart and a Grad-CAM heatmap.",
       bold_lead="Image analysis.")
bullet(" When the top confidence is below 0.55 the system abstains and tells the user to see a "
       "dermatologist; when the malignant-as-a-group probability is at least 0.50 it flags the case as "
       "possibly malignant.",
       bold_lead="Abstention and risk flag.")
bullet(" Each analysis is saved to the user's history (scores only); the History page shows totals, "
       "flagged/abstained counts and average confidence.",
       bold_lead="Prediction history.")
bullet(" The dashboard shows accuracy, macro-F1, malignant recall, macro ROC-AUC, per-class recall, "
       "a confusion matrix and a per-class metrics table, all from stored test metrics.",
       bold_lead="Performance dashboard.")
image(ASSETS / "page_dashboard.png", width_in=6.0)
caption("Figure 5.4: Model performance dashboard (real metrics from the test split)")
image(ASSETS / "page_history.png", width_in=6.0)
caption("Figure 5.5: Prediction history with per-user statistics")
image(ASSETS / "page_dataset.png", width_in=6.0)
caption("Figure 5.6: Dataset page with class distribution and integrity snapshot")
image(ASSETS / "gradcam_pair.png", width_in=4.6)
caption("Figure 5.7: Grad-CAM explanation — original lesion and the regions the model used")
para(
    "The evaluation was performed on the lesion-disjoint test split (1,298 images). The current "
    "checkpoint (EfficientNet-B0 with a frozen backbone, eight epochs, class-weighted loss, "
    "temperature T = 0.706) reaches the following test results:"
)
caption("Table 5.2: Test-split performance of the current model (enet_head_8ep)")
table(
    ["Metric", "Value"],
    [
        ["Accuracy", "59.6%"],
        ["Macro-F1", "0.401"],
        ["Weighted F1", "0.642"],
        ["Macro ROC-AUC (one-vs-rest)", "0.862"],
        ["Malignant-as-a-group recall", "75.7%"],
        ["Melanoma recall", "51.2%"],
    ],
    widths=[3.3, 1.8], font_size=10.5,
)
para(
    "The metrics are deliberately reported honestly. Accuracy is modest because the dataset is "
    "severely imbalanced (nevus is about 68% of images) and the backbone was frozen; macro-F1 and "
    "per-class recall are the meaningful measures. Full fine-tuning on a GPU is the documented path to "
    "higher accuracy."
)
h2("5.7 Security Measures")
bullet(" Passwords are hashed with bcrypt (12 rounds); plaintext passwords are never stored.",
       bold_lead="Password hashing.")
bullet(" Login issues a signed JWT (expires in 7 days); protected routes verify the Bearer token, "
       "and every prediction is scoped to its owner (user_id).",
       bold_lead="Authentication and authorisation.")
bullet(" Every SQL statement uses parameterised queries ($1, $2, …), preventing SQL injection.",
       bold_lead="Injection protection.")
bullet(" Request bodies and inputs are validated with Zod; uploads are checked for MIME type and size "
       "on the server and re-validated by decoding the bytes in the Python service.",
       bold_lead="Input validation.")
bullet(" helmet sets security headers, CORS is restricted to configured origins, and rate limiting is "
       "applied globally (with a stricter limit on the prediction endpoint).",
       bold_lead="Hardening.")
bullet(" Secrets (JWT_SECRET, database credentials) live in backend/.env, which is gitignored; the "
       "example file contains only placeholders.",
       bold_lead="Secrets management.")
bullet(" Uploaded images are kept in memory and never written to disk or the database; only derived "
       "scores are stored.",
       bold_lead="Privacy.")
bullet(" The error handler never leaks stack traces or database internals to clients in production.",
       bold_lead="Error handling.")
h2("5.8 Challenges Faced and Solutions")
caption("Table 5.1: Challenges and solutions")
table(
    ["Challenge", "How it was solved"],
    [
        ["Severe class imbalance (nevus ~68%, dermatofibroma ~1%)",
         "Inverse-frequency class weights in the loss (weighted cross-entropy, with focal loss as an "
         "option) and macro-F1-based model selection instead of accuracy."],
        ["Data leakage from multiple images of the same lesion",
         "Built lesion-disjoint, class-stratified splits with StratifiedGroupKFold (0 lesions spanning "
         "splits), and split by lesion_id, never by image."],
        ["929 images listed in the metadata were missing from disk",
         "Wrote an integrity audit (ml/integrity.py) that reconciles metadata with disk, produced an "
         "integrity_report.json and a missing_images.csv, and trained only on the 9,086 usable images."],
        ["No GPU available (CPU-only laptop)",
         "Used transfer learning with a frozen EfficientNet-B0 backbone and 224 px inputs; a Colab GPU "
         "notebook was provided for full fine-tuning."],
        ["Overconfident neural-network predictions",
         "Applied temperature scaling, fitted on the validation split, and added an abstention rule "
         "when confidence is below 0.55."],
        ["Combining a Node.js web stack with a PyTorch model",
         "Separated concerns: Node/Express handles HTTP, auth, SQL and uploads; an internal FastAPI "
         "service (localhost only) owns the model and is proxied by Express."],
        ["Grad-CAM output shape did not match the image",
         "Upsampled the coarse 7×7 feature-map CAM to 224×224 before overlaying the heatmap."],
        ["Protecting a medical-adjacent app",
         "No image persistence, JWT auth, bcrypt hashing, parameterised SQL, Zod validation, helmet, "
         "CORS allow-list, rate limiting and a visible medical disclaimer."],
    ],
    widths=[2.3, 4.2], font_size=9.8,
)

# ============================ CHAPTER 6 ============================
h1("Chapter 6: Deployment")
h2("6.1 Hosting Platform and Live Link")
para(
    "The project is currently run locally as three processes: PostgreSQL (port 5432), the FastAPI "
    "inference service (127.0.0.1:8000, internal) and the Express API plus frontend (port 4000). The "
    "application is accessed at http://localhost:4000. A public hosting link is to be added here once "
    "the project is deployed to a cloud platform; a production-hardening checklist is documented in "
    "DEPLOY.md (bind FastAPI to localhost, put Express behind a TLS reverse proxy, use a strong "
    "JWT_SECRET, a least-privilege database role, NODE_ENV=production and restricted CORS origins)."
)
h2("6.2 Deployment Steps")
bullet("Install Python dependencies from app/requirements.txt into a virtual environment and install "
       "backend dependencies with npm install.")
bullet("Configure backend/.env with DATABASE_URL (or PG* variables), a strong JWT_SECRET and "
       "ML_SERVICE_URL.")
bullet("Create the database and apply the schema: node scripts/create_db.js and npm run migrate.")
bullet("Start the inference service (app\\run_service.bat) so the model loads once on 127.0.0.1:8000.")
bullet("Register the trained model's metrics: node scripts/register_model.js enet_head_8ep.")
bullet("Start the API and frontend with npm start, then open http://localhost:4000.")
bullet("For production: run the FastAPI service bound to localhost, place Express behind an "
       "nginx/Caddy reverse proxy with TLS, set NODE_ENV=production and restrict CORS_ORIGINS.")

# ============================ CHAPTER 7 ============================
h1("Chapter 7: Conclusion and Future Work")
h2("7.1 Conclusion")
para(
    "DermScreen met its objectives. The HAM10000 dataset was audited, 929 missing images were "
    "identified, and lesion-disjoint, class-stratified splits were built. An EfficientNet-B0 "
    "transfer-learning classifier was trained with class-weighted loss and evaluated honestly "
    "(test macro-F1 0.401, macro ROC-AUC 0.862, malignant-as-a-group recall 75.7%), with temperature "
    "calibration, an abstention rule and a Grad-CAM explanation. These were delivered through a "
    "complete full-stack web application with JWT authentication, bcrypt hashing, Zod validation, a "
    "PostgreSQL database, prediction history and a live metrics dashboard. Compared with the "
    "objectives in Chapter 1, the data-integrity, modelling, honest-evaluation, explainability and "
    "full-stack-engineering objectives were all achieved; public cloud hosting remains the one open "
    "deployment item."
)
h2("7.2 Limitations")
bullet("The current checkpoint uses a frozen backbone, so accuracy and macro-F1 are modest; rare "
       "classes (dermatofibroma, vascular lesion) are poorly learned.")
bullet("The model is trained on dermatoscopic images of predominantly light skin and may not "
       "generalise to smartphone photographs or darker skin tones.")
bullet("Grad-CAM is an approximate explanation and is not proof of correct reasoning.")
bullet("The system is a research prototype and is not clinically validated or a medical device.")
bullet("The frontend relies on Tailwind CSS and Chart.js from CDNs, requiring an internet connection.")
h2("7.3 Future Enhancements")
bullet("Full fine-tuning of the backbone on a GPU (the provided Colab notebook) and comparison with a "
       "ResNet50 baseline, selected by macro-F1 and melanoma recall.")
bullet("A public cloud deployment with continuous integration and automated tests.")
bullet("Test-time augmentation and richer calibration (reliability diagrams) for better confidence.")
bullet("Support for mobile-camera photos and testing fairness across skin tones.")
bullet("An admin panel for managing model versions and reviewing aggregate statistics.")

# ============================ REFERENCES ============================
h1("References")
refs = [
    "[1] P. Tschandl, C. Rosendahl, and H. Kittler, “The HAM10000 dataset, a large collection of "
    "multi-source dermatoscopic images of common pigmented skin lesions,” Scientific Data, vol. 5, "
    "2018. [Online]. Available: https://doi.org/10.1038/sdata.2018.161",
    "[2] M. Tan and Q. V. Le, “EfficientNet: Rethinking model scaling for convolutional neural "
    "networks,” in Proc. ICML, 2019.",
    "[3] R. R. Selvaraju et al., “Grad-CAM: Visual explanations from deep networks via gradient-based "
    "localization,” in Proc. IEEE ICCV, 2017.",
    "[4] C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, “On calibration of modern neural networks,” "
    "in Proc. ICML, 2017.",
    "[5] T.-Y. Lin et al., “Focal loss for dense object detection,” in Proc. IEEE ICCV, 2017.",
    "[6] A. Paszke et al., “PyTorch: An imperative style, high-performance deep learning library,” "
    "in NeurIPS, 2019. [Online]. Available: https://pytorch.org",
    "[7] OpenJS Foundation, “Node.js Documentation.” [Online]. Available: https://nodejs.org/docs",
    "[8] Express, “Express — Node.js web application framework.” [Online]. Available: "
    "https://expressjs.com",
    "[9] FastAPI, “FastAPI documentation.” [Online]. Available: https://fastapi.tiangolo.com",
    "[10] PostgreSQL Global Development Group, “PostgreSQL Documentation.” [Online]. Available: "
    "https://www.postgresql.org/docs",
    "[11] ISIC Archive, “The International Skin Imaging Collaboration.” [Online]. Available: "
    "https://www.isic-archive.com",
]
for r in refs:
    para(r, size=11, space_after=6)

# ============================ APPENDIX A ============================
h1("Appendix A: User Manual")
h3("A.1 For a visitor")
bullet("Open http://localhost:4000 to view the home page.")
bullet("Use the top navigation to visit Performance, Dataset and About.")
bullet("Click “Create account” to register with an email and a password of at least 8 characters.")
h3("A.2 For a registered user")
bullet("Sign in with your email and password.")
bullet("Open the Analyze page, drag and drop (or click to browse) a lesion image (JPEG/PNG/WEBP/BMP, "
       "≤ 10 MB).")
bullet("Leave “Show Grad-CAM explanation” checked and click “Analyze image”.")
bullet("Read the predicted class, confidence, urgency banner (possible malignant / low confidence / "
       "low concern), the probability chart and the Grad-CAM heatmap. If the model is unsure it will "
       "advise you to see a dermatologist.")
bullet("Open History to review your past analyses and statistics.")
h3("A.3 For an instructor / evaluator")
bullet("Open the Performance page to see the real test metrics (accuracy, macro-F1, malignant recall, "
       "ROC-AUC, per-class recall, confusion matrix and per-class table).")
bullet("Check the system health at GET /api/health, which reports the status of the API, database and "
       "inference service.")
image(ASSETS / "page_predict_empty.png", width_in=5.8)
caption("Figure A.1: Analyze page before uploading an image")

# ============================ APPENDIX B ============================
h1("Appendix B: Source Code Link")
para("GitHub repository: [link]")
para("The full source code (ml/ package, app/ inference service, backend/ API and frontend, and the "
     "notebooks) is available at the repository above. In line with the template guidance, the full "
     "source code is not pasted into this report.")

# ============================ APPENDIX C ============================
h1("Appendix C: Team Contribution")
para("This project was completed as a group effort. Each member's contribution is summarised below.")
caption("Table C.1: Team contribution")
table(
    ["Member Name", "Roll No.", "Tasks Completed"],
    [
        ["[Name 1]", "[Roll No.]",
         "Data acquisition and integrity audit; lesion-disjoint split design; EDA notebook."],
        ["[Name 2]", "[Roll No.]",
         "Model training (EfficientNet-B0), evaluation and calibration; Grad-CAM and inference service."],
        ["[Name 3]", "[Roll No.]",
         "Express API, authentication and security, PostgreSQL schema, frontend pages and deployment "
         "preparation."],
    ],
    widths=[1.35, 1.0, 4.15], font_size=10,
)

doc.save(OUT)
print("saved", OUT)
