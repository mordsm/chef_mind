"""Check that the public browser loads the corrected speech-confidence handling."""
from playwright.sync_api import sync_playwright


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='msedge', headless=True)
    page = browser.new_page()
    page.goto('https://chef-mind-gateway.chef-mind.workers.dev/', timeout=45000)
    page.wait_for_function("typeof startRecognizer === 'function'")
    assert 'voice.js?v=20261109-8' in page.content()
    assert page.evaluate("startRecognizer.toString().includes('finalConfidences')")
    browser.close()
print('Live browser loaded corrected voice recognition')
