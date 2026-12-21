"""Day 5: export the Streamlit dashboard pages as PNG screenshots and one PDF.

Needs the app running (streamlit run dashboard/app.py) and Playwright's
Chromium (pip install playwright && python -m playwright install chromium).
Writes dashboard/screenshots/page<N>_<name>.png and dashboard/Dashboard.pdf.

Run: python dashboard/export_dashboard.py [--url http://localhost:8501]
"""
import argparse
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

APP_DIR = Path(__file__).resolve().parent
SHOTS = APP_DIR / "screenshots"
PAGES = [("", "industry_overview"), ("performance", "fund_performance"),
         ("investors", "investor_analytics"), ("sip-market", "sip_market_trends"),
         ("projections", "projections"),
         ("portfolio", "portfolio_optimiser")]


def capture(url):
    """Screenshot every page at 1600 px wide and return the PNG paths."""
    SHOTS.mkdir(exist_ok=True)
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)
        for i, (slug, name) in enumerate(PAGES, start=1):
            page.goto(f"{url}/{slug}")
            page.wait_for_selector("[data-testid='stMetric']", timeout=60000)
            page.wait_for_selector(".js-plotly-plot", timeout=60000)
            page.wait_for_timeout(4000)   # let every Plotly chart finish drawing
            # Streamlit scrolls inside its own container, so grow the viewport to the content height.
            height = page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollHeight")
            page.set_viewport_size({"width": 1600, "height": max(1000, height + 40)})
            page.wait_for_timeout(1500)
            path = SHOTS / f"page{i}_{name}.png"
            page.screenshot(path=str(path), full_page=True)
            page.set_viewport_size({"width": 1600, "height": 1000})
            paths.append(path)
            print("saved", path.relative_to(APP_DIR.parent))
        browser.close()
    return paths


def to_pdf(paths):
    """Combine the page screenshots into dashboard/Dashboard.pdf."""
    images = [Image.open(p).convert("RGB") for p in paths]
    out = APP_DIR / "Dashboard.pdf"
    images[0].save(out, save_all=True, append_images=images[1:], resolution=150)
    print("saved", out.relative_to(APP_DIR.parent))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8501")
    to_pdf(capture(parser.parse_args().url.rstrip("/")))
