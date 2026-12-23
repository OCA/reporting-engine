/* Copyright 2026 Binhex <https://www.binhex.cloud>
 * License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {downloadReport, getReportUrl} from "@web/webclient/actions/reports/utils";
import {Component} from "@odoo/owl";
import {Dialog} from "@web/core/dialog/dialog";
import {_t} from "@web/core/l10n/translation";
import {browser} from "@web/core/browser/browser";
import {rpc} from "@web/core/network/rpc";
import {user} from "@web/core/user";
import {registry} from "@web/core/registry";

// Keep mobile printing available, unlike hidePDFJSButtons (@web/core/utils/pdfjs), which also hides
// Print and Download on mobile devices.
const PDFJS_HIDDEN_BUTTONS_STYLE = `#secondaryOpenFile, #viewBookmark, #viewBookmarkSeparator {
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
    const context = {...user.context, ...action.context};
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
    downloadReport.wkhtmltopdfStatusProm ||= rpc("/report/check_wkhtmltopdf");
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
