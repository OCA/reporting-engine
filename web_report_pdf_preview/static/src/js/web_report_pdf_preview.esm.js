/** @odoo-module **/
/* Copyright 2026 Binhex <https://www.binhex.cloud>
 * License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {downloadReport, getReportUrl} from "@web/webclient/actions/reports/utils";
import {Component} from "@odoo/owl";
import {Dialog} from "@web/core/dialog/dialog";
import {_t} from "@web/core/l10n/translation";
import {browser} from "@web/core/browser/browser";
import {registry} from "@web/core/registry";

// Same selectors as hidePDFJSButtons (@web/libs/pdfjs), which also hides
// Print and Download on mobile devices.
const PDFJS_HIDDEN_BUTTONS_STYLE = `button#secondaryOpenFile.secondaryToolbarButton, button#openFile.toolbarButton,
a#secondaryViewBookmark.secondaryToolbarButton, a#viewBookmark.toolbarButton {
display: none !important;
}`;

export class ReportPdfPreviewDialog extends Component {
    static template = "web_report_pdf_preview.ReportPdfPreviewDialog";
    static components = {Dialog};
    static props = {
        close: Function,
        title: String,
        pdfUrl: String,
    };

    setup() {
        this.viewerUrl = `/web/static/lib/pdfjs/web/viewer.html?file=${encodeURIComponent(
            this.props.pdfUrl
        )}`;
    }

    onIframeLoad(ev) {
        const doc = ev.target.contentDocument;
        if (doc && doc.head) {
            const style = doc.createElement("style");
            style.textContent = PDFJS_HIDDEN_BUTTONS_STYLE;
            doc.head.appendChild(style);
        }
    }

    onClickOpenInNewTab() {
        browser.open(this.props.pdfUrl, "_blank");
    }
}

// Fetch the PDF of the report action, or return null when the server answers
// with anything else, so that the core download shows the error.
async function fetchReportPdf(action, env) {
    const context = {...env.services.user.context, ...action.context};
    const url = new URL(getReportUrl(action, "pdf"), browser.location.origin);
    url.searchParams.set("context", JSON.stringify(context));
    env.services.ui.block();
    try {
        const response = await browser.fetch(url.pathname + url.search);
        const contentType = response.headers.get("Content-Type") || "";
        if (!response.ok || !contentType.startsWith("application/pdf")) {
            return null;
        }
        return await response.blob();
    } finally {
        env.services.ui.unblock();
    }
}

export async function pdfPreviewHandler(action, options, env) {
    if (action.report_type !== "qweb-pdf" || !action.pdf_preview) {
        return false;
    }
    downloadReport.wkhtmltopdfStatusProm ||= env.services.rpc(
        "/report/check_wkhtmltopdf"
    );
    const status = await downloadReport.wkhtmltopdfStatusProm;
    if (!["ok", "upgrade"].includes(status)) {
        return false;
    }
    const pdf = await fetchReportPdf(action, env);
    if (!pdf) {
        return false;
    }
    if (status === "upgrade") {
        env.services.notification.add(
            _t(
                "You should upgrade your version of Wkhtmltopdf to at least 0.12.0 in order to get a correct display of headers and footers as well as support for table-breaking between pages."
            ),
            {sticky: true, title: _t("Report")}
        );
    }
    // The wizard is closed before the preview opens: the dialog service
    // pops the last dialog of its stack when any of them is removed.
    const {onClose} = options;
    if (action.close_on_report_download) {
        await env.services.action.doAction(
            {type: "ir.actions.act_window_close"},
            {onClose}
        );
    } else if (onClose) {
        onClose();
    }
    const pdfUrl = URL.createObjectURL(pdf);
    env.services.dialog.add(
        ReportPdfPreviewDialog,
        {title: action.name, pdfUrl},
        {onClose: () => URL.revokeObjectURL(pdfUrl)}
    );
    return true;
}

registry
    .category("ir.actions.report handlers")
    .add("web_report_pdf_preview", pdfPreviewHandler);
