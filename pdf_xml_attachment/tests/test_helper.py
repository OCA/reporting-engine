# Copyright 2022 Camptocamp SA
# @author: Simone Orsi <simahawk@gmail.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
import io
import os
from struct import error as StructError

from lxml import etree

from odoo.tests.common import TransactionCase
from odoo.tools.pdf import (
    OdooPdfFileReader,
    OdooPdfFileWriter,
    PdfReadError,
)

from odoo.addons.pdf_xml_attachment.utils import PDFParser


def read_test_file(filename, mode="r"):
    path = os.path.join(os.path.dirname(__file__), "fixtures", filename)
    with open(path, mode) as thefile:
        return thefile.read()


class TestPDFHelperUtils(TransactionCase):
    def test_parse_xml(self):
        pdf_content = read_test_file("pdf_with_xml_test.pdf", mode="rb")
        res = PDFParser(pdf_content).get_xml_files()
        fname, xml_root = next(iter(res.items()))
        self.assertEqual(fname, "factur-x.xml")
        self.assertTrue(isinstance(xml_root, etree._Element))

    def test_get_xml_files_swallable_exceptions(self):
        exc = PDFParser(b"").get_xml_files_swallable_exceptions()
        self.assertEqual(exc, (NotImplementedError, StructError, PdfReadError))

    def test_pdf_without_attachments(self):
        with io.BytesIO() as buffer:
            writer = OdooPdfFileWriter()
            writer.add_blank_page(100, 100)
            writer.write(buffer)
            pdf_content = buffer.getvalue()
        self.assertEqual(PDFParser(pdf_content).get_xml_files(), {})

    def test_skips_non_xml_attachments(self):
        pdf_content = read_test_file("pdf_with_xml_test.pdf", mode="rb")
        with io.BytesIO(pdf_content) as reader_buffer, io.BytesIO() as out:
            reader = OdooPdfFileReader(reader_buffer, strict=False)
            writer = OdooPdfFileWriter()
            writer.clone_reader_document_root(reader)
            writer.add_attachment("dummy.bin", b"not xml")
            writer.write(out)
            pdf_content = out.getvalue()
        res = PDFParser(pdf_content).get_xml_files()
        self.assertEqual(list(res.keys()), ["factur-x.xml"])


class TestPDFHelper(TransactionCase):
    def test_get_xml(self):
        pdf_content = read_test_file("pdf_with_xml_test.pdf", mode="rb")
        res = self.env["pdf.xml.tool"].pdf_get_xml_files(pdf_content)
        fname, xml_root = next(iter(res.items()))
        self.assertEqual(fname, "factur-x.xml")
        self.assertTrue(isinstance(xml_root, etree._Element))

    def test_get_xml_fail(self):
        with self.assertLogs(
            "odoo.addons.pdf_xml_attachment.models.helper", level="ERROR"
        ) as log_catcher:
            self.assertEqual(self.env["pdf.xml.tool"].pdf_get_xml_files(b""), {})
            self.assertIn("PDF file parsing failed:", log_catcher.output[0])

    def test_embed_xml(self):
        pdf_content = read_test_file("pdf_with_xml_test.pdf", mode="rb")
        filename = "test"
        xml = b"<root>test</root>"
        newpdf_content = self.env["pdf.xml.tool"].pdf_embed_xml(
            pdf_content, filename, xml
        )
        attachments = self.env["pdf.xml.tool"].pdf_get_xml_files(newpdf_content)
        self.assertTrue(filename in attachments)
        etree_content = attachments[filename]
        self.assertEqual(xml, etree.tostring(etree_content))
