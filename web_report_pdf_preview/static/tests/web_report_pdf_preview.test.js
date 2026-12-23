/* Copyright 2026 Binhex <https://www.binhex.cloud>
 * License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {afterEach, expect, test} from "@odoo/hoot";
import {animationFrame} from "@odoo/hoot-mock";
import {
    contains,
    defineModels,
    getService,
    models,
    mountWithCleanup,
    onRpc,
    patchWithCleanup,
} from "@web/../tests/web_test_helpers";
import {onMounted} from "@odoo/owl";
import {download} from "@web/core/network/download";
import {user} from "@web/core/user";
import {WebClient} from "@web/webclient/webclient";
import {ReportPdfPreviewDialog} from "@web_report_pdf_preview/js/web_report_pdf_preview.esm";
import {ReportAction} from "@web/webclient/actions/reports/report_action";
import {browser} from "@web/core/browser/browser";
import {downloadReport} from "@web/webclient/actions/reports/utils";

class Partner extends models.Model {
    _views = {form: "<form/>"};
}
defineModels([Partner]);
afterEach(() => {
    delete downloadReport.wkhtmltopdfStatusProm;
});

const BLOB_URL = "blob:web_report_pdf_preview";
const VIEWER_URL = `/web/static/lib/pdfjs/web/viewer.html?file=${encodeURIComponent(
    BLOB_URL
)}`;

let lastFetchUrl = null;

function previewAction(values = {}) {
    return {
        type: "ir.actions.report",
        name: "Preview Report",
        report_name: "preview_report",
        report_type: "qweb-pdf",
        pdf_preview: true,
        context: {active_ids: [99], report_option: "preview"},
        data: null,
        ...values,
    };
}

function pdfResponse() {
    return new Response(new Blob(["%PDF-1.4"], {type: "application/pdf"}), {
        status: 200,
        headers: {"Content-Type": "application/pdf"},
    });
}

// Patch everything the handler touches outside the web client: the blob
// URL, the core download, wkhtmltopdf and the iframe of the dialog, which
// loads about:blank so that pdf.js is not started.
function setupPreview(server) {
    const {status = "ok"} = server;
    patchWithCleanup(download, {
        _download: (options) => {
            expect.step(options.url);
            return Promise.resolve();
        },
    });
    patchWithCleanup(browser, {open: (url) => expect.step(`open ${url}`)});
    patchWithCleanup(URL, {
        createObjectURL: () => BLOB_URL,
        revokeObjectURL: (url) => expect.step(`revoke ${url}`),
    });
    patchWithCleanup(ReportPdfPreviewDialog.prototype, {
        setup() {
            super.setup(...arguments);
            const url = this.viewerUrl;
            onMounted(() => expect.step(`viewer ${url}`));
            this.viewerUrl = "about:blank";
        },
    });
    patchWithCleanup(ReportAction.prototype, {
        setup() {
            super.setup(...arguments);
            this.reportUrl = "about:blank";
        },
    });
    onRpc("/report/check_wkhtmltopdf", () => {
        expect.step(`wkhtmltopdf ${status}`);
        return status;
    });
}

async function createPreviewClient(server = {}) {
    setupPreview(server);
    await mountWithCleanup(WebClient);
    patchWithCleanup(browser, {
        fetch: async (url) => {
            expect.step(`fetch ${url.split("?")[0]}`);
            lastFetchUrl = url;
            return (server.response || pdfResponse)();
        },
    });
    if (server.status) {
        patchWithCleanup(getService("notification"), {
            add: () => expect.step("notify"),
        });
    }
}

async function doPreview(action, options) {
    await getService("action").doAction(action, options);
    await animationFrame();
}

test("opens preview dialog instead of downloading", async () => {
    await createPreviewClient();
    const ui = getService("ui");
    const onBlock = () => expect.step("block");
    const onUnblock = () => expect.step("unblock");
    ui.bus.addEventListener("BLOCK", onBlock);
    ui.bus.addEventListener("UNBLOCK", onUnblock);

    await doPreview(previewAction());

    expect.verifySteps([
        "wkhtmltopdf ok",
        "block",
        "fetch /report/pdf/preview_report/99",
        "unblock",
        `viewer ${VIEWER_URL}`,
    ]);
    const url = new URL(lastFetchUrl, browser.location.origin);
    expect(JSON.parse(url.searchParams.get("context"))).toEqual({
        ...user.context,
        ...previewAction().context,
    });
    expect(".o_dialog .modal-title").toHaveText("Preview Report");
    expect(".o_dialog .modal-dialog.modal-xl").toHaveCount(1);
    expect(".o_dialog iframe.o_web_report_pdf_preview_iframe").toHaveCount(1);
});

test("closes the wizard behind the preview", async () => {
    await createPreviewClient();
    await getService("action").doAction(
        {
            type: "ir.actions.act_window",
            name: "Wizard",
            res_model: "partner",
            views: [[false, "form"]],
            target: "new",
        },
        {onClose: () => expect.step("wizard closed")}
    );
    expect(".o_technical_modal .o_form_view").toHaveCount(1);

    await doPreview(previewAction({close_on_report_download: true}));

    expect(".o_technical_modal .o_form_view").toHaveCount(0);
    expect(".o_dialog iframe.o_web_report_pdf_preview_iframe").toHaveCount(1);
    expect.verifySteps([
        "wkhtmltopdf ok",
        "fetch /report/pdf/preview_report/99",
        "wizard closed",
        `viewer ${VIEWER_URL}`,
    ]);
});

test("calls onClose without close flag", async () => {
    await createPreviewClient();

    await doPreview(previewAction(), {
        onClose: () => expect.step("on close"),
    });

    expect.verifySteps([
        "wkhtmltopdf ok",
        "fetch /report/pdf/preview_report/99",
        "on close",
        `viewer ${VIEWER_URL}`,
    ]);
    expect(".o_dialog iframe.o_web_report_pdf_preview_iframe").toHaveCount(1);
});

test("open in new tab reuses the blob", async () => {
    await createPreviewClient();
    await doPreview(previewAction());
    expect.verifySteps([
        "wkhtmltopdf ok",
        "fetch /report/pdf/preview_report/99",
        `viewer ${VIEWER_URL}`,
    ]);

    await contains(".o_dialog .modal-footer .btn-primary").click();

    expect.verifySteps([`open ${BLOB_URL}`]);
    expect(".o_dialog iframe.o_web_report_pdf_preview_iframe").toHaveCount(1);
});

test("close revokes the blob url", async () => {
    await createPreviewClient();
    await doPreview(previewAction());
    expect.verifySteps([
        "wkhtmltopdf ok",
        "fetch /report/pdf/preview_report/99",
        `viewer ${VIEWER_URL}`,
    ]);

    await contains(".o_dialog .modal-footer .btn-secondary").click();

    expect.verifySteps([`revoke ${BLOB_URL}`]);
    expect(".o_dialog").toHaveCount(0);
});

test("hides open file and bookmark buttons", async () => {
    await createPreviewClient();
    for (const userAgent of ["Mozilla/5.0 (X11; Linux x86_64)", "Android"]) {
        patchWithCleanup(browser, {navigator: {...browser.navigator, userAgent}});
        await doPreview(previewAction());
        const iframe = document.querySelector(".o_web_report_pdf_preview_iframe");
        iframe.dispatchEvent(new Event("load"));
        await animationFrame();

        const css = [...iframe.contentDocument.head.querySelectorAll("style")]
            .map((style) => style.textContent)
            .join("\n");
        for (const id of ["secondaryOpenFile", "viewBookmark"]) {
            expect(css).toInclude("#" + id);
        }
        for (const id of [
            "printButton",
            "downloadButton",
            "secondaryPrint",
            "secondaryDownload",
        ]) {
            expect(css).not.toInclude("#" + id);
        }
        await contains(".o_dialog .modal-footer .btn-secondary").click();
    }
    expect.verifySteps([
        "wkhtmltopdf ok",
        "fetch /report/pdf/preview_report/99",
        `viewer ${VIEWER_URL}`,
        `revoke ${BLOB_URL}`,
        "fetch /report/pdf/preview_report/99",
        `viewer ${VIEWER_URL}`,
        `revoke ${BLOB_URL}`,
    ]);
});

test("reports without preview keep the core download", async () => {
    await createPreviewClient();

    await doPreview(previewAction({pdf_preview: false}));
    await doPreview(previewAction({report_type: "qweb-text"}));
    expect.verifySteps(["wkhtmltopdf ok", "/report/download", "/report/download"]);
    expect(".o_dialog").toHaveCount(0);

    await doPreview(previewAction({report_type: "qweb-html"}));
    expect(".o_content iframe").toHaveCount(1);
    expect(".o_dialog").toHaveCount(0);
    expect.verifySteps([]);
});

test("wkhtmltopdf not ok falls back to core", async () => {
    await createPreviewClient({status: "install"});

    await doPreview(previewAction());

    expect.verifySteps(["wkhtmltopdf install", "notify"]);
    expect(".o_content iframe").toHaveCount(1);
    expect(".o_dialog").toHaveCount(0);
});

test("wkhtmltopdf upgrade still previews", async () => {
    await createPreviewClient({status: "upgrade"});

    await doPreview(previewAction());

    expect.verifySteps([
        "wkhtmltopdf upgrade",
        "fetch /report/pdf/preview_report/99",
        "notify",
        `viewer ${VIEWER_URL}`,
    ]);
    expect(".o_dialog iframe.o_web_report_pdf_preview_iframe").toHaveCount(1);
});

test("server error falls back to core download", async () => {
    const server = {};
    await createPreviewClient(server);

    server.response = () => new Response("Internal Server Error", {status: 500});
    await doPreview(previewAction());
    expect.verifySteps([
        "wkhtmltopdf ok",
        "fetch /report/pdf/preview_report/99",
        "/report/download",
    ]);
    expect(".o_dialog").toHaveCount(0);

    server.response = () =>
        new Response("<html></html>", {
            status: 200,
            headers: {"Content-Type": "text/html"},
        });
    await doPreview(previewAction());
    expect.verifySteps(["fetch /report/pdf/preview_report/99", "/report/download"]);
    expect(".o_dialog").toHaveCount(0);
});
