"""Fetch a tab as plain text from the tab page's data store."""

from __future__ import annotations

import re

from playwright.async_api import async_playwright
from playwright_stealth import Stealth

# The tab page exposes its data store on window.UGAPP (older versions embed
# it as JSON in a .js-store element); the tab text is pre-formatted monospace
# content with [ch]/[tab] markers around chords.
_EXTRACT_JS = """() => {
    let data = window.UGAPP?.store?.page?.data;
    if (!data) {
        const el = document.querySelector('.js-store');
        try { data = JSON.parse(el?.getAttribute('data-content'))?.store?.page?.data; } catch {}
    }
    const view = data?.tab_view;
    const meta = view?.meta;
    return {
        content: view?.wiki_tab?.content ?? null,
        tuning: meta?.tuning?.value ?? null,
        key: meta?.tonality ?? null,
        capo: meta?.capo ?? null,
    };
}"""


def clean_markup(content: str) -> str:
    """Convert UG wiki markup ([ch], [tab]) to plain text."""
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    content = re.sub(r"\[/?(?:ch|tab)\]", "", content)
    return content.strip("\n")


def render_text(tab: dict) -> str:
    """Build the final text file content from extracted tab data."""
    header = [
        f"{label}: {tab[key]}"
        for label, key in (("Tuning", "tuning"), ("Key", "key"), ("Capo", "capo"))
        if tab.get(key)
    ]
    text = clean_markup(tab["content"])
    if header:
        return "   ".join(header) + "\n\n" + text + "\n"
    return text + "\n"


async def fetch_text(url: str) -> str:
    """
    Fetch a UG tab page and return the tab as plain text.

    Reads the tab content directly from the page's embedded JSON store,
    so no print view or PDF rendering is involved.

    Args:
        url: Full URL to the tab page.

    Returns:
        The tab text, with a Tuning/Key/Capo header when available.
    """
    stealth = Stealth()
    async with stealth.use_async(async_playwright()) as p:
        browser = await p.chromium.launch(
            headless=True,
            channel="chrome",
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            viewport={"width": 1200, "height": 900},
        )
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="load", timeout=30000)
            tab = await page.evaluate(_EXTRACT_JS)
            if not tab or not tab.get("content"):
                body = (await page.inner_text("body")).lower()
                if "security verification" in body:
                    raise RuntimeError(
                        "Cloudflare blocked the tab page. "
                        "Try again in a moment, or check your network."
                    )
                raise RuntimeError("Could not find the tab text on the page.")
        finally:
            await browser.close()

    return render_text(tab)
