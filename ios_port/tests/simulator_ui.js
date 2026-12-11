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
        return checks;
    } finally {
        if (q('#find-dialog')?.open) q('#find-dialog [data-find-close]')?.click();
    }
})())
