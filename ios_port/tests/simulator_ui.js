// Run only in the CI simulator: exercise the shipped page's original event handlers.
JSON.stringify((() => {
    const checks = {};
    const q = (selector) => document.querySelector(selector);
    const visible = (el) => !!el && el.getClientRects().length > 0 &&
        getComputedStyle(el).visibility === 'visible';
    try {
        q('#find-pill')?.click();
        const dialog = q('#find-dialog');
        const input = q('#find-q');
        checks.searchOpens = dialog?.open === true && visible(input);
        if (!checks.searchOpens) return checks;

        input.value = 'open a save on this computer';
        input.dispatchEvent(new Event('input', {bubbles: true}));
        const row = Array.from(dialog.querySelectorAll('[role="option"]'))
            .find(el => el.querySelector('.fo-t')?.textContent.trim() === 'Open a save on this computer');
        checks.searchFindsLocalPicker = visible(row);
        if (!checks.searchFindsLocalPicker) return checks;

        dialog.querySelector('[data-find-close]').click();
        checks.searchCloses = !dialog.open;

        q('#main [data-act="open-local-pick"]')?.click();
        const picker = q('#main details[data-keep="localPick"]');
        const fileInput = picker?.querySelector('input[data-local-open]:not(:disabled)');
        checks.localPickerOpens = picker?.open === true && visible(fileInput?.closest('label'));
        if (checks.localPickerOpens) {
            const bytes = Uint8Array.from(atob(__SG_FIXTURE__), char => char.charCodeAt(0));
            const transfer = new DataTransfer();
            transfer.items.add(new File([bytes], 'SARC0005', {type: 'application/octet-stream'}));
            fileInput.files = transfer.files;
            checks.fixtureSelected = fileInput.files[0]?.name === 'SARC0005';
            if (checks.fixtureSelected) {
                window.__sgFixtureRoundTrip = {imported: false, exportStarted: false, exported: null};
                const result = window.__sgFixtureRoundTrip;
                const click = HTMLAnchorElement.prototype.click;
                let timeout;
                HTMLAnchorElement.prototype.click = function (...args) {
                    if (result.exportStarted && this.download === 'SARC0005' && this.href.startsWith('blob:')) {
                        HTMLAnchorElement.prototype.click = click;
                        clearTimeout(timeout);
                        // Check the exact downloadable bytes without opening the native save dialog.
                        fetch(this.href).then(res => res.arrayBuffer()).then(buffer => {
                            const data = new Uint8Array(buffer);
                            result.exported = data.length === bytes.length && data.every((v, i) => v === bytes[i]);
                        }, () => { result.exported = false; });
                        return;
                    }
                    return click.apply(this, args);
                };
                const locate = setInterval(() => {
                    const button = q('#main [data-act="local-export"]:not(:disabled)');
                    if (!visible(button)) return;
                    clearInterval(locate);
                    result.imported = true;
                    result.exportStarted = true;
                    button.click();
                }, 500);
                timeout = setTimeout(() => {
                    clearInterval(locate);
                    HTMLAnchorElement.prototype.click = click;
                    result.exported = false;
                }, 150000);
                fileInput.dispatchEvent(new Event('change', {bubbles: true}));
            }
        }
        return checks;
    } finally {
        if (q('#find-dialog')?.open) q('#find-dialog [data-find-close]')?.click();
    }
})())
