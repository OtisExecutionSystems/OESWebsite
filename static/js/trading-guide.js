const share = document.querySelector('[data-share-rules]');
if (navigator.clipboard?.writeText) {
    share.textContent = 'Copy link to the 14 rules';
    share.addEventListener('click', async event => {
        event.preventDefault();
        const status = document.querySelector('#share-status');
        try {
            await navigator.clipboard.writeText(share.href);
            status.textContent = ' Link copied.';
        } catch {
            location.hash = 'rules';
            status.textContent = ' Copy the link from your address bar.';
        }
    });
}
