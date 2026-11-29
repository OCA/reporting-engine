/** @odoo-module **/
/* global QUnit */
/* Copyright 2026 Binhex <https://www.binhex.cloud>
 * License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {
    ReportPdfPreviewDialog,
    pdfPreviewHandler,
} from "@web_report_pdf_preview/js/web_report_pdf_preview.esm";
import {
    click,
    getFixture,
    mockDownload,
    nextTick,
    patchWithCleanup,
} from "@web/../tests/helpers/utils";
import {
    createWebClient,
    doAction,
    getActionManagerServerData,
} from "@web/../tests/webclient/helpers";
import {ReportAction} from "@web/webclient/actions/reports/report_action";
import {browser} from "@web/core/browser/browser";
import {downloadReport} from "@web/webclient/actions/reports/utils";
import {makeFakeNotificationService} from "@web/../tests/helpers/mock_services";
import {registerCleanup} from "@web/../tests/helpers/cleanup";
import {registry} from "@web/core/registry";

const BLOB_URL = "blob:web_report_pdf_preview";
const VIEWER_URL = `/web/static/lib/pdfjs/web/viewer.html?file=${encodeURIComponent(
    BLOB_URL
)}`;

let serverData = null;
let target = null;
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
function setupPreview(assert, server = {}) {
    const {status = "ok"} = server;
    mockDownload((options) => {
        assert.step(options.url);
        return Promise.resolve();
    });
    patchWithCleanup(browser, {open: (url) => assert.step(`open ${url}`)});
    patchWithCleanup(URL, {
        createObjectURL: () => BLOB_URL,
        revokeObjectURL: (url) => assert.step(`revoke ${url}`),
    });
    patchWithCleanup(ReportPdfPreviewDialog.prototype, {
        setup() {
            super.setup(...arguments);
            assert.step(`viewer ${this.viewerUrl}`);
            this.viewerUrl = "about:blank";
        },
    });
    patchWithCleanup(ReportAction.prototype, {
        setup() {
            super.setup(...arguments);
            this.reportUrl = "about:blank";
        },
    });
    return async (route) => {
        if (route === "/report/check_wkhtmltopdf") {
            assert.step(`wkhtmltopdf ${status}`);
            return status;
        }
    };
}

// The mock server replaces browser.fetch with a JSON-only fake when the web
// client is created, so the PDF request is patched afterwards.
async function createPreviewClient(assert, server = {}) {
    const mockRPC = setupPreview(assert, server);
    const webClient = await createWebClient({serverData, mockRPC});
    patchWithCleanup(browser, {
        fetch: async (url) => {
            assert.step(`fetch ${url.split("?")[0]}`);
            lastFetchUrl = url;
            return (server.response || pdfResponse)();
        },
    });
    return webClient;
}

// The dialog service mounts the preview on the next render, after the action
// is done.
async function doPreview(webClient, action, options) {
    await doAction(webClient, action, options);
    await nextTick();
}

function addFakeNotification(assert) {
    registry.category("services").add(
        "notification",
        makeFakeNotificationService(() => assert.step("notify"))
    );
}

QUnit.module("web_report_pdf_preview", (hooks) => {
    hooks.beforeEach(() => {
        serverData = getActionManagerServerData();
        target = getFixture();
        // The test setup empties this registry before each test.
        registry
            .category("ir.actions.report handlers")
            .add("web_report_pdf_preview", pdfPreviewHandler);
        registerCleanup(() => {
            delete downloadReport.wkhtmltopdfStatusProm;
        });
    });

    QUnit.test("opens preview dialog instead of downloading", async (assert) => {
        const webClient = await createPreviewClient(assert);
        const ui = webClient.env.services.ui;
        const onBlock = () => assert.step("block");
        const onUnblock = () => assert.step("unblock");
        ui.bus.addEventListener("BLOCK", onBlock);
        ui.bus.addEventListener("UNBLOCK", onUnblock);
        registerCleanup(() => {
            ui.bus.removeEventListener("BLOCK", onBlock);
            ui.bus.removeEventListener("UNBLOCK", onUnblock);
        });

        await doPreview(webClient, previewAction());

        assert.verifySteps([
            "wkhtmltopdf ok",
            "block",
            "fetch /report/pdf/preview_report/99",
            "unblock",
            `viewer ${VIEWER_URL}`,
        ]);
        const url = new URL(lastFetchUrl, browser.location.origin);
        assert.deepEqual(JSON.parse(url.searchParams.get("context")), {
            lang: "en",
            uid: 7,
            tz: "taht",
            active_ids: [99],
            report_option: "preview",
        });
        assert.containsOnce(target, ".o_dialog .modal-dialog.modal-xl");
        assert.strictEqual(
            target.querySelector(".o_dialog .modal-title").textContent,
            "Preview Report"
        );
        assert.containsOnce(target, ".o_dialog iframe.o_web_report_pdf_preview_iframe");
    });

    QUnit.test("closes the wizard behind the preview", async (assert) => {
        const webClient = await createPreviewClient(assert);
        await doAction(webClient, 5, {onClose: () => assert.step("wizard closed")});
        assert.containsOnce(target, ".o_technical_modal .o_form_view");

        await doPreview(webClient, previewAction({close_on_report_download: true}));

        assert.containsNone(target, ".o_technical_modal .o_form_view");
        assert.containsOnce(target, ".o_dialog iframe.o_web_report_pdf_preview_iframe");
        assert.verifySteps([
            "wkhtmltopdf ok",
            "fetch /report/pdf/preview_report/99",
            "wizard closed",
            `viewer ${VIEWER_URL}`,
        ]);
    });

    QUnit.test("calls onClose without close flag", async (assert) => {
        const webClient = await createPreviewClient(assert);

        await doPreview(webClient, previewAction(), {
            onClose: () => assert.step("on close"),
        });

        assert.verifySteps([
            "wkhtmltopdf ok",
            "fetch /report/pdf/preview_report/99",
            "on close",
            `viewer ${VIEWER_URL}`,
        ]);
        assert.containsOnce(target, ".o_dialog iframe.o_web_report_pdf_preview_iframe");
    });

    QUnit.test("open in new tab reuses the blob", async (assert) => {
        const webClient = await createPreviewClient(assert);
        await doPreview(webClient, previewAction());
        assert.verifySteps([
            "wkhtmltopdf ok",
            "fetch /report/pdf/preview_report/99",
            `viewer ${VIEWER_URL}`,
        ]);

        await click(target, ".o_dialog .modal-footer .btn-primary");

        assert.verifySteps([`open ${BLOB_URL}`]);
        assert.containsOnce(target, ".o_dialog iframe.o_web_report_pdf_preview_iframe");
    });

    QUnit.test("close revokes the blob url", async (assert) => {
        const webClient = await createPreviewClient(assert);
        await doPreview(webClient, previewAction());
        assert.verifySteps([
            "wkhtmltopdf ok",
            "fetch /report/pdf/preview_report/99",
            `viewer ${VIEWER_URL}`,
        ]);

        await click(target, ".o_dialog .modal-footer .btn-secondary");

        assert.verifySteps([`revoke ${BLOB_URL}`]);
        assert.containsNone(target, ".o_dialog");
    });

    QUnit.test("hides open file and bookmark buttons", async (assert) => {
        const webClient = await createPreviewClient(assert);
        for (const userAgent of ["Mozilla/5.0 (X11; Linux x86_64)", "Android"]) {
            patchWithCleanup(browser, {navigator: {...browser.navigator, userAgent}});
            await doPreview(webClient, previewAction());
            const iframe = target.querySelector(".o_web_report_pdf_preview_iframe");
            iframe.dispatchEvent(new Event("load"));
            await nextTick();

            const css = [...iframe.contentDocument.head.querySelectorAll("style")]
                .map((style) => style.textContent)
                .join("\n");
            for (const id of [
                "openFile",
                "secondaryOpenFile",
                "viewBookmark",
                "secondaryViewBookmark",
            ]) {
                assert.ok(css.includes(`#${id}.`), `${userAgent}: hides ${id}`);
            }
            for (const id of [
                "print",
                "download",
                "secondaryPrint",
                "secondaryDownload",
            ]) {
                assert.notOk(css.includes(`#${id}.`), `${userAgent}: keeps ${id}`);
            }
            await click(target, ".o_dialog .modal-footer .btn-secondary");
        }
        assert.verifySteps([
            "wkhtmltopdf ok",
            "fetch /report/pdf/preview_report/99",
            `viewer ${VIEWER_URL}`,
            `revoke ${BLOB_URL}`,
            "fetch /report/pdf/preview_report/99",
            `viewer ${VIEWER_URL}`,
            `revoke ${BLOB_URL}`,
        ]);
    });

    QUnit.test("reports without preview keep the core download", async (assert) => {
        const webClient = await createPreviewClient(assert);

        await doPreview(webClient, previewAction({pdf_preview: false}));
        await doPreview(webClient, previewAction({report_type: "qweb-text"}));
        assert.verifySteps(["wkhtmltopdf ok", "/report/download", "/report/download"]);
        assert.containsNone(target, ".o_dialog");

        await doPreview(webClient, previewAction({report_type: "qweb-html"}));
        assert.containsOnce(target, ".o_content iframe");
        assert.containsNone(target, ".o_dialog");
        assert.verifySteps([]);
    });

    QUnit.test("wkhtmltopdf not ok falls back to core", async (assert) => {
        addFakeNotification(assert);
        const webClient = await createPreviewClient(assert, {status: "install"});

        await doPreview(webClient, previewAction());

        assert.verifySteps(["wkhtmltopdf install", "notify"]);
        assert.containsOnce(target, ".o_content iframe");
        assert.containsNone(target, ".o_dialog");
    });

    QUnit.test("wkhtmltopdf upgrade still previews", async (assert) => {
        addFakeNotification(assert);
        const webClient = await createPreviewClient(assert, {status: "upgrade"});

        await doPreview(webClient, previewAction());

        assert.verifySteps([
            "wkhtmltopdf upgrade",
            "fetch /report/pdf/preview_report/99",
            "notify",
            `viewer ${VIEWER_URL}`,
        ]);
        assert.containsOnce(target, ".o_dialog iframe.o_web_report_pdf_preview_iframe");
    });

    QUnit.test("server error falls back to core download", async (assert) => {
        const server = {};
        const webClient = await createPreviewClient(assert, server);

        server.response = () => new Response("Internal Server Error", {status: 500});
        await doPreview(webClient, previewAction());
        assert.verifySteps([
            "wkhtmltopdf ok",
            "fetch /report/pdf/preview_report/99",
            "/report/download",
        ]);
        assert.containsNone(target, ".o_dialog");

        server.response = () =>
            new Response("<html></html>", {
                status: 200,
                headers: {"Content-Type": "text/html"},
            });
        await doPreview(webClient, previewAction());
        assert.verifySteps(["fetch /report/pdf/preview_report/99", "/report/download"]);
        assert.containsNone(target, ".o_dialog");
    });
});
