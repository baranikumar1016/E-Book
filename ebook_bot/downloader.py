
import re
import requests

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

from reportlab.platypus import (
    BaseDocTemplate,
    PageTemplate,
    Frame,
    Paragraph,
    Spacer,
    PageBreak,
    KeepTogether
)

# FIXED IMPORT
from reportlab.platypus.tableofcontents import TableOfContents


# --------------------------------
# DOWNLOAD BOOK
# --------------------------------

def download_file(url):

    response = requests.get(
        url,
        timeout=60
    )

    response.raise_for_status()

    return response.content


# --------------------------------
# CUSTOM BOOK DOCUMENT
# --------------------------------

class BookDocument(BaseDocTemplate):

    def __init__(self, filename, title):

        super().__init__(
            filename,
            pagesize=A4,
            rightMargin=0.85 * inch,
            leftMargin=0.85 * inch,
            topMargin=0.85 * inch,
            bottomMargin=0.8 * inch
        )

        self.book_title = title

        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="book_frame"
        )

        self.addPageTemplates([
            PageTemplate(
                id="book",
                frames=frame,
                onPage=self.add_page_number
            )
        ])

    def add_page_number(self, canvas, doc):

        canvas.saveState()

        if doc.page > 1:

            canvas.setFont("Times-Italic", 9)

            canvas.drawCentredString(
                A4[0] / 2,
                A4[1] - 0.5 * inch,
                self.book_title[:70]
            )

            canvas.setStrokeColor(colors.grey)

            canvas.line(
                0.85 * inch,
                0.65 * inch,
                A4[0] - 0.85 * inch,
                0.65 * inch
            )

            canvas.setFont("Times-Roman", 9)

            canvas.drawCentredString(
                A4[0] / 2,
                0.45 * inch,
                str(doc.page - 2)
            )

        canvas.restoreState()

    # Reset chapter counter on each build pass
    def beforeDocument(self):

        self.chapter_number = 0

    # Add chapters to table of contents
    def afterFlowable(self, flowable):

        if isinstance(flowable, Paragraph):

            if flowable.style.name == "ChapterHeading":

                self.chapter_number += 1

                heading = flowable.getPlainText()

                key = f"chapter-{self.chapter_number}"

                self.canv.bookmarkPage(key)

                self.canv.addOutlineEntry(
                    heading,
                    key,
                    0,
                    False
                )

                self.notify(
                    "TOCEntry",
                    (0, heading, self.page, key)
                )


# --------------------------------
# CLEAN GUTENBERG TEXT
# --------------------------------

def clean_book_text(text):

    text = text.replace("\r\n", "\n")

    start = re.search(
        r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*",
        text,
        re.IGNORECASE | re.DOTALL
    )

    if start:
        text = text[start.end():]

    end = re.search(
        r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*",
        text,
        re.IGNORECASE | re.DOTALL
    )

    if end:
        text = text[:end.start()]

    return text.strip()


# --------------------------------
# DETECT CHAPTER HEADINGS
# --------------------------------

def is_chapter_heading(block):

    block = block.strip()

    if len(block) > 120:
        return False

    patterns = [
        r"^(?:CHAPTER|PART)\s+(?:[IVXLCDM]+|\d+)",
        r"^[IVXLCDM]+\.\s+[A-Z][A-Z ,'-]+$",
        r"^CHAPTER\s+[IVXLCDM]+$"
    ]

    return any(
        re.match(pattern, block, re.IGNORECASE)
        for pattern in patterns
    ) or (
        block.isupper()
        and len(block) > 3
        and len(block.split()) <= 12
    )


# --------------------------------
# CREATE PROFESSIONAL PDF
# --------------------------------

def create_pdf(text, title, author=""):

    buffer = BytesIO()

    doc = BookDocument(
        buffer,
        title
    )

    styles = getSampleStyleSheet()

    # Title style
    title_style = ParagraphStyle(
        "BookTitle",
        fontName="Times-Bold",
        fontSize=26,
        leading=34,
        alignment=TA_CENTER,
        spaceAfter=25
    )

    # Author style
    author_style = ParagraphStyle(
        "BookAuthor",
        fontName="Times-Italic",
        fontSize=16,
        leading=22,
        alignment=TA_CENTER
    )

    # Chapter style
    chapter_style = ParagraphStyle(
        "ChapterHeading",
        fontName="Times-Bold",
        fontSize=17,
        leading=24,
        alignment=TA_CENTER,
        spaceBefore=30,
        spaceAfter=25,
        keepWithNext=True
    )

    # Body text style
    body_style = ParagraphStyle(
        "BookBody",
        fontName="Times-Roman",
        fontSize=11,
        leading=16,
        alignment=TA_JUSTIFY,
        firstLineIndent=25,
        spaceAfter=8,
        allowWidows=0,
        allowOrphans=0
    )

    # TOC title
    toc_title_style = ParagraphStyle(
        "TOCTitle",
        fontName="Times-Bold",
        fontSize=20,
        leading=28,
        alignment=TA_CENTER,
        spaceAfter=25
    )

    # ----------------------------
    # TITLE PAGE
    # ----------------------------

    story = []

    story.append(
        Spacer(1, 2.2 * inch)
    )

    story.append(
        Paragraph(
            escape(title),
            title_style
        )
    )

    story.append(
        Spacer(1, 0.3 * inch)
    )

    if author:

        story.append(
            Paragraph(
                escape(author),
                author_style
            )
        )

    story.append(PageBreak())

    # ----------------------------
    # TABLE OF CONTENTS
    # ----------------------------

    story.append(
        Paragraph(
            "Table of Contents",
            toc_title_style
        )
    )

    toc = TableOfContents()

    toc.levelStyles = [
        ParagraphStyle(
            "TOCEntry",
            fontName="Times-Roman",
            fontSize=11,
            leading=19,
            leftIndent=10,
            rightIndent=10,
            spaceBefore=4
        )
    ]

    story.append(toc)

    story.append(PageBreak())

    # ----------------------------
    # BOOK CONTENT
    # ----------------------------

    text = clean_book_text(text)

    blocks = re.split(
        r"\n\s*\n",
        text
    )

    for block in blocks:

        block = block.strip()

        if not block:
            continue

        block = re.sub(
            r"\s+",
            " ",
            block
        )

        # Ignore isolated page numbers
        if re.fullmatch(r"\d+", block):
            continue

        # Chapter headings
        if is_chapter_heading(block):

            story.append(
                KeepTogether([
                    Spacer(1, 12),

                    Paragraph(
                        escape(block.title() if block.isupper() else block),
                        chapter_style
                    )
                ])
            )

        else:

            story.append(
                Paragraph(
                    escape(block),
                    body_style
                )
            )

    # ----------------------------
    # GENERATE PDF
    # ----------------------------

    doc.multiBuild(story)

    buffer.seek(0)

    return buffer
