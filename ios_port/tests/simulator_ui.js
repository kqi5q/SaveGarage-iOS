// Run only in the CI simulator: exercise the shipped page's original event handlers.
window.__sgSmokeChecks = JSON.stringify((() => {
    const checks = {};
    const q = (selector) => document.querySelector(selector);
    const visible = (el) => !!el && el.getClientRects().length > 0 &&
        getComputedStyle(el).visibility === 'visible';
    try {
        const viewport = q('meta[name="viewport"]')?.content || '';
        checks.previewViewport = document.documentElement.hasAttribute('data-sg-ios-preview') &&
            viewport.includes('maximum-scale=1') && viewport.includes('user-scalable=no') &&
            Math.abs((window.visualViewport?.scale ?? 0) - 1) < .01;
        q('#find-pill')?.click();
        const dialog = q('#find-dialog');
        const input = q('#find-q');
        checks.searchOpens = dialog?.open === true && visible(input);
        if (!checks.searchOpens) return checks;
        checks.searchFitsPhone = dialog.getBoundingClientRect().width <= window.innerWidth + 1 &&
            parseFloat(getComputedStyle(input).fontSize) >= 16;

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
        checks.localFileTouchTarget = !!fileInput && fileInput.getBoundingClientRect().width >= 44 &&
            fileInput.getBoundingClientRect().height >= 44;
        if (checks.localPickerOpens) {
            const bytes = Uint8Array.from(atob(__SG_FIXTURE__), char => char.charCodeAt(0));
            const transfer = new DataTransfer();
            transfer.items.add(new File([bytes], 'SARC0005', {type: 'application/octet-stream'}));
            fileInput.files = transfer.files;
            checks.fixtureSelected = fileInput.files[0]?.name === 'SARC0005';
            if (checks.fixtureSelected) {
                window.__sgFixtureRoundTrip = {
                    imported: false, openedMoneyTab: false, editEntered: false,
                    savePressed: false, editSaved: false, exportStarted: false, exported: null,
                };
                const result = window.__sgFixtureRoundTrip;
                const locate = setInterval(() => {
                    if (!result.openedMoneyTab) {
                        const moneyTab = q('#main [data-act="tab"][data-tab="money"]');
                        if (!visible(moneyTab)) return;
                        result.imported = true;
                        result.openedMoneyTab = true;
                        moneyTab.click();
                    }
                    if (!result.editEntered) {
                        const cash = q('#panel .cashfield input[data-edit="money"]');
                        if (!visible(cash) || cash.dataset.init !== '500') return;
                        cash.value = '750';
                        result.editEntered = true;
                        cash.dispatchEvent(new Event('input', {bubbles: true}));
                    }
                    if (!result.savePressed) {
                        const save = q('#pending [data-act="save"]:not(:disabled)');
                        if (!visible(save)) return;
                        result.savePressed = true;
                        save.click();
                    }
                    if (q('#pending-title')?.textContent.trim() !== 'Edits saved on this computer') return;
                    result.editSaved = true;
                    const button = q('#pending [data-act="local-export"]:not(:disabled)');
                    if (!visible(button)) return;
                    clearInterval(locate);
                    result.exportStarted = true;
                    button.click();
                }, 500);
                setTimeout(() => {
                    clearInterval(locate);
                    if (result.exported === null) result.exported = false;
                }, 220000);
                fileInput.dispatchEvent(new Event('change', {bubbles: true}));
            }
        }
        return checks;
    } finally {
        if (q('#find-dialog')?.open) q('#find-dialog [data-find-close]')?.click();
    }
})())
