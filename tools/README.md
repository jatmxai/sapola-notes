# PDF To Word Converters

## Figure Extraction

Use `extract_pdf_figures.py` to render labeled figure regions from a PDF into PNG files. It names figures like:

- `Fig. 18.18` -> `fig_18_018.png`
- duplicate/panel crops -> `fig_18_018_a.png`, `fig_18_018_b.png`

Extract all figures from Vishram Singh Anatomy Vol 2 into `images/`:

```powershell
python .\tools\extract_pdf_figures.py ".\Vishram Singh Textbook of Anatomy Vol 2.pdf" ".\images" --include-caption --overwrite
```

Extract only one chapter:

```powershell
python .\tools\extract_pdf_figures.py ".\Vishram Singh Textbook of Anatomy Vol 2.pdf" ".\images\chapter_18" --chapter 18 --include-caption --overwrite
```

Extract only selected PDF pages:

```powershell
python .\tools\extract_pdf_figures.py ".\Vishram Singh Textbook of Anatomy Vol 2.pdf" ".\images\uterus" --pages 286-290 --include-caption --overwrite
```

The script also creates `figure_index.csv` with file name, PDF page number, figure number, and caption.

Use `pdf_to_editable_word.py` when you want PDF text to become editable Word text and the remaining non-text content to be inserted as images.

It uses PyMuPDF and python-docx:

- Text blocks become editable Word paragraphs.
- Image blocks are inserted as images.
- Image-only/scanned pages are inserted as full-page images with a note, because OCR is required before scanned text can become editable.

## Main Tool: Editable Text + Images

Convert a PDF and create the DOCX beside it:

```powershell
python .\tools\pdf_to_editable_word.py ".\Vishram Singh Textbook of Anatomy Vol 2.pdf"
```

Convert to a specific output file:

```powershell
python .\tools\pdf_to_editable_word.py ".\pdfs\uterovaginal-prolapse-uterus-answer.pdf" ".\pdfs\uterovaginal-prolapse-uterus-answer-from-pdf.docx" --overwrite
```

Do not add `Page 1`, `Page 2` headings:

```powershell
python .\tools\pdf_to_editable_word.py ".\some-file.pdf" ".\some-file.docx" --overwrite --no-page-headings
```

Convert only selected pages from a large book:

```powershell
python .\tools\pdf_to_editable_word.py ".\Vishram Singh Textbook of Anatomy Vol 2.pdf" ".\pdfs\vishram-vol2-pages-260-274.docx" --pages 260-274 --overwrite
```

## Optional Tool: Microsoft Word PDF Import

Use `pdf-to-word.ps1` if you want Microsoft Word itself to import the PDF layout. This can preserve layout better, but Word may show conversion prompts or take a long time for some PDFs.

It uses Microsoft Word's built-in PDF import:

- Text becomes editable when Word can recognize it as text.
- Figures, diagrams, scanned parts, and complex page elements are kept as images or Word objects as Word decides.
- Very image-only/scanned PDFs may still need OCR before text can become editable.

### Examples

Convert a PDF and create the DOCX beside it:

```powershell
.\tools\pdf-to-word.ps1 ".\Vishram Singh Textbook of Anatomy Vol 2.pdf"
```

Convert to a specific output file:

```powershell
.\tools\pdf-to-word.ps1 ".\pdfs\uterovaginal-prolapse-uterus-answer.pdf" ".\pdfs\uterovaginal-prolapse-uterus-answer.docx" -Overwrite
```

Open the DOCX after conversion:

```powershell
.\tools\pdf-to-word.ps1 ".\some-file.pdf" ".\some-file.docx" -Overwrite -OpenAfter
```
