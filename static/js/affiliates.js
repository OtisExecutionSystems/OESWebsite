// Copy the exact provider destination used by the card. Never read the clipboard.
export async function copyPublicValue(link, clipboard = globalThis.navigator?.clipboard) {
    const href = link?.getAttribute('href');
    if (!href?.startsWith('https://')) return false;
    try {
        if (!clipboard?.writeText) return false;
        await clipboard.writeText(href);
        return true;
    } catch {
        return false;
    }
}

for (const button of document.querySelectorAll('[data-affiliate-copy]')) {
    const card = button.closest('.affiliate-card');
    const link = card.querySelector('a.affiliate-button--primary');
    const status = card.querySelector('[role="status"]');
    if (!link || !status || !navigator.clipboard?.writeText) continue;
    button.hidden = false;
    button.addEventListener('click', async () => {
        status.textContent = await copyPublicValue(link) ? 'Link copied.' : 'Use the provider button’s Copy Link menu.';
    });
}
