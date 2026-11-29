To print a report that has *Preview PDF* checked:

1. Open the document or select the records in a list, and choose the
   report in the *Print* menu.
2. Odoo generates the PDF and shows it in a dialog with the Odoo PDF
   viewer. The file is not downloaded.
3. Use the viewer to read, print or download the PDF.
4. Use *Open in new tab* to open the same PDF in the browser viewer, or
   *Close* to close the dialog.

![PDF report in the preview dialog](../static/description/report_pdf_preview_dialog.png)

The dialog title is the name of the report. When the report is launched
from a wizard that closes after printing, the wizard is closed and the
dialog stays open.

Reports without *Preview PDF*, and reports that are not PDF, are
downloaded or shown as before. If the PDF cannot be generated, or the
wkhtmltopdf installation is not usable, Odoo falls back to its standard
download and shows its usual message or error.
