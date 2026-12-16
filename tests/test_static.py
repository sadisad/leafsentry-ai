from importlib import resources

from leafsentry.api import create_app
from tests.fakes import FakePredictor
from tests.test_api import request


def test_root_serves_operator_console() -> None:
    response = request(create_app(predictor=FakePredictor()), "GET", "/")

    assert response.status_code == 200
    assert "LeafSentry" in response.text
    assert 'id="upload-form"' in response.text
    assert 'aria-live="polite"' in response.text
    assert "not a field-validated diagnosis" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in response.headers["content-security-policy"]


def test_favicon_is_served_without_a_console_404() -> None:
    response = request(create_app(predictor=FakePredictor()), "GET", "/static/favicon.svg")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")


def test_static_assets_are_packaged_and_use_accessible_states() -> None:
    static = resources.files("leafsentry").joinpath("static")
    html = static.joinpath("index.html").read_text(encoding="utf-8")
    css = static.joinpath("app.css").read_text(encoding="utf-8")
    javascript = static.joinpath("app.js").read_text(encoding="utf-8")

    assert ":focus-visible" in css
    assert "prefers-reduced-motion" in css
    assert "@media (max-width:" in css
    assert "IBM Plex Sans" in css
    assert "aria-busy" in javascript
    assert "fetch(" in javascript
    assert "innerHTML" not in javascript
    assert "/v1/predictions/crops" in javascript
    assert "/v1/suitability" in javascript
    assert 'id="suitability-form"' in html
    assert "data-sample=" in html
    assert "Open Leaf Triage" in javascript
    assert static.joinpath("fonts").joinpath("ibm-plex-sans-400.woff2").is_file()
    assert static.joinpath("fonts").joinpath("ibm-plex-mono-400.woff2").is_file()
    assert static.joinpath("samples").joinpath("accepted-angular-leaf-spot.jpg").is_file()
    assert static.joinpath("samples").joinpath("abstained-ambiguous-leaf.jpg").is_file()
    assert static.joinpath("samples").joinpath("abstained-underexposed.jpg").is_file()
    assert static.joinpath("samples").joinpath("paddy-blast.jpg").is_file()
    assert static.joinpath("samples").joinpath("paddy-healthy.jpg").is_file()
    assert static.joinpath("samples").joinpath("ATTRIBUTION.md").is_file()
    html = static.joinpath("index.html").read_text(encoding="utf-8")
    assert 'id="camera-input"' in html
    assert 'capture="environment"' in html
    assert 'data-lang="id"' in html
    assert 'data-i18n="footer_copy"' in html
    assert 'data-i18n="footer_api"' in html
    assert "96&nbsp;\u00d7&nbsp;96&nbsp;px" in html
    assert "safe-area-inset-bottom" in css
    assert ".footer-links a" in css
    assert "CROP_SCOPE_NOTES_ID" in javascript
    assert "scrollOutputIntoViewOnMobile" in javascript
    assert 'id="export-triage-json"' in html
    assert 'id="print-triage-report"' in html
    assert 'id="export-suit-json"' in html
    assert 'id="print-suit-report"' in html
    assert "@media print" in css
    assert "downloadJsonReport" in javascript
    assert 'id="batch-result"' in html
    assert "multiple" in html
    assert "/v1/predictions/batch" in javascript
    assert "renderBatchResult" in javascript
    assert 'id="history-panel"' in html
    assert "exportHistoryCsv" in javascript
    assert "leafsentry.fieldLog.v1" in javascript
    assert 'id="export-suit-csv"' in html
    assert 'id="copy-suit-link"' in html
    assert "buildSuitabilityShareUrl" in javascript
    assert 'id="export-batch-csv"' in html
    assert "exportBatchCsv" in javascript
    assert "preset_garut" in html
    assert 'id="crop-catalog-panel"' in html
    assert "/v1/suitability/crops" in javascript
    assert "data-catalog-filter" in html
    assert "matchesCatalogFilter" in javascript
    assert 'id="suit-curl-snippet"' in html
    assert "updateSuitabilityCurlSnippet" in javascript
    assert 'id="btn-suit-gps"' in html
    assert "navigator.geolocation" in javascript
    assert "data-history-filter" in html
    assert "filterHistoryEntries" in javascript
    assert "data-batch-filter" in html
    assert "renderBatchItems" in javascript
