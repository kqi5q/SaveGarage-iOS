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
        // Use the same markup/classes as clSliders, but no player data or change events.
        // This is a layout regression, in addition to the actual save round trip below.
        const testCard = document.createElement('section');
        testCard.className = 'bs-view';
        testCard.innerHTML = '<div class="cl-sliders"><div class="cl-sl-list"><div class="cl-sl">' +
            '<label>Body weight: long translated label</label><input type="range" min="0" max="10" value="5">' +
            '<output class="cl-sl-v">+1.0</output><span class="cl-sl-n">in the save</span>' +
            '<button class="btn small quiet cl-sl-x" type="button">×</button></div></div></div>';
        q('#main').prepend(testCard);
        try {
            const row = testCard.querySelector('.cl-sl'), range = row.querySelector('input');
            const r = range.getBoundingClientRect(), b = row.getBoundingClientRect();
            const reset = row.querySelector('button').getBoundingClientRect();
            checks.bodySliderLayout = r.width >= b.width * .92 && r.height >= 44 &&
                reset.width >= 44 && reset.height >= 44 && r.top >= reset.bottom &&
                getComputedStyle(range).touchAction === 'none';
            checks.pageWidthFixed = document.documentElement.scrollWidth <= window.innerWidth + 1 &&
                getComputedStyle(document.documentElement).overflowX === 'clip';
        } finally {
            testCard.remove();
        }
        // Geometry regression uses the shipped CSS, the same wrapper markup,
        // controls and panels as the Wardrobe module. No save or 3D assets needed.
        const style = document.createElement('style');
        style.textContent = __SG_WARDROBE_CSS__;
        document.head.append(style);
        const shell = document.createElement('div');
        shell.className = 'wdx wdx-shell';
        Object.assign(shell.dataset, {wdxLayout:'phone',wdxFull:'true',wdxSheet:'half',wdxPanel:'browse',wdxQuick:'false',wdxPhoto:'false'});
        shell.innerHTML = '<header class="wdx-bar"><button class="wdx-sb">Back</button><div class="wdx-who"><button class="wdx-who-b">Lucia</button><button class="wdx-who-b">Jason</button></div><div class="wdx-bar-end"><button class="wdx-sb">Undo</button><button class="wdx-sb">Redo</button><button class="wdx-sb">More</button></div></header>' +
          '<section class="wdx-stage"><div class="wdx-view"></div></section><div class="sg-ios-sheet-controls"><button class="wdx-grip"><span></span></button><button class="sg-ios-sheet-mode">3D</button><button class="sg-ios-sheet-mode">Split</button><button class="sg-ios-sheet-mode">List</button></div>' +
          '<div class="wdx-side"><section class="wdx-panel wdx-p-browse"><div class="wdx-browse"><div class="wdx-br"><div class="wdx-br-body"><div class="wdx-br-cats"><label class="sg-ios-category"><select><option>Everything · 1387</option><option>Full outfits · 21</option></select></label><button data-wdx-cat="all">Everything</button></div><div class="wdx-br-main"><div class="wdx-br-scroll"></div></div></div></div></div></section></div>' +
          '<footer class="wdx-foot"><nav class="wdx-tabs"><button class="wdx-tab">Looks</button><button class="wdx-tab">Browse</button><button class="wdx-tab">Wearing</button><button class="wdx-tab">Share</button><button class="wdx-tab wdx-tab-write" data-wdx-write>Write</button></nav></footer>';
        document.body.append(shell);
        try {
          const stage = shell.querySelector('.wdx-stage'), panel = shell.querySelector('.wdx-panel'), write = shell.querySelector('[data-wdx-write]');
          const viewportH = shell.getBoundingClientRect().height;
          const splitStage = stage.getBoundingClientRect().height, splitPanel = panel.getBoundingClientRect().height;
          checks.wardrobeSplit = splitStage >= Math.min(200, viewportH * .29) && splitPanel > 80;
          const picker = shell.querySelector('select');
          checks.wardrobeCategory = visible(picker) && picker.getBoundingClientRect().height >= 44 &&
            getComputedStyle(shell.querySelector('[data-wdx-cat]')).display === 'none';
          const fits = () => write.getBoundingClientRect().height >= 44 && write.getBoundingClientRect().bottom <= window.innerHeight + 1 &&
            shell.getBoundingClientRect().right <= window.innerWidth + 1;
          let dockFits = fits();
          shell.dataset.wdxSheet = 'peek';
          const previewStage = stage.getBoundingClientRect().height;
          checks.wardrobePreview = previewStage > splitStage + 50 && getComputedStyle(panel).visibility === 'hidden';
          dockFits = dockFits && fits();
          shell.dataset.wdxSheet = 'full';
          checks.wardrobeList = panel.getBoundingClientRect().height >= splitPanel && stage.getBoundingClientRect().height >= 100 && visible(panel);
          checks.wardrobeWriteVisible = dockFits && fits();
        } finally { shell.remove(); style.remove(); }
        // Real Studio shell and its actual CSS in WKWebView; the separate browser
        // test exercises the live engine and actual save edits.
        window.SGSmartOutfit.open({
          lang:()=> 'en', context:()=> 'simulator-layout', who:()=> 'jason',
          load:async()=>{}, character:()=>null, slots:()=>[{slot:'563e915a',number:1,empty:true,name:''}],
          before:()=>[], pic:()=>'', api:async()=>{}, stage:async()=>{}
        });
        const sos=q('.sos-dialog[open]'), dock=sos?.querySelector('.sos-footer');
        checks.smartOutfitFullscreen=!!sos && sos.getBoundingClientRect().width<=window.innerWidth+1 &&
          sos.getBoundingClientRect().height>=window.innerHeight-2 && sos.scrollWidth<=window.innerWidth+2;
        checks.smartOutfitFooter=!!dock && dock.getBoundingClientRect().bottom<=window.innerHeight+1 &&
          dock.querySelector('[data-sos="apply"]').getBoundingClientRect().height>=44;
        sos?.close();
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
        // The visible label is the touch target. WKWebView's overlay input
        // excludes the label's borders, so measure the label plus the
        // coverage of the input (not a second independent 44-point box).
        const labelRect = fileInput?.closest('label')?.getBoundingClientRect();
        const inputRect = fileInput?.getBoundingClientRect();
        checks.localFileTouchTarget = !!labelRect && !!inputRect &&
            labelRect.width >= 44 && labelRect.height >= 44 &&
            inputRect.width >= labelRect.width - 4 && inputRect.height >= labelRect.height - 4;
        console.info('SAVEGARAGE_TOUCH_GEOMETRY', JSON.stringify({label: labelRect, input: inputRect}));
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
                        // Exercise the real embedded HTTP engine with the same WebKit
                        // transport the studio uses on the user's iPhone.
                        if (!result.smartStarted) {
                            result.smartStarted = true;
                            (async()=>{
                                try {
                                    const state = await (await fetch('/api/state',{cache:'no-store'})).json();
                                    const req={file:state.slots[0].file,selectionId:state.selectionId,who:'lucia',prompt:'Black cyberpunk outfit with futuristic mask and glasses',level:'Extreme',density:100};
                                    const r=await window.SGSmartOutfit.transport('/api/smart-outfit/generate',req);
                                    result.smartGenerated=Array.isArray(r.variants)&&r.variants.length===5&&r.variants.every(x=>x.verifiedRoundTrip);
                                }catch(e){result.smartGenerated=false;result.smartError=String(e.code||e.message||'error').slice(0,120);}
                            })();
                        }
                        if(result.smartGenerated!==true)return;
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
