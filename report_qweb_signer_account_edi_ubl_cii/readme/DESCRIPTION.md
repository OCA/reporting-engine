Makes `report_qweb_signer` compatible with `account_edi_ubl_cii`.

When an invoice is sent, `account_edi_ubl_cii` embeds a Factur-X XML in its PDF.
`report_qweb_signer` has signed that PDF already, so the signature becomes invalid.
This module postpones the signature of the invoice PDF until the XML is embedded.
