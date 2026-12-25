# Garage Mobile — Preview 5 / Smart Outfit Studio

Based on `ios-layout-preview4` at `b2562cadf4e3f578aa9e9828b36ba2469cb80b49`. Preview 4 is the rollback baseline, not overwritten. The experimental branch has its own app bundle ID and version 1.67.1 (build 5).

## Studio
Open a supported local story-mode save, Wardrobe and gear → Smart Outfit Studio. Choose Lucia or Jason, a level and a listed outfit slot. Describe the outfit in Arabic or English; Extreme is the default. The five proposals use the actual item catalogue, outfit evidence, state and layer constraints. The original editor remains available. An occupied slot or experimental pieces require explicit acknowledgment. Before submitting, the engine checks and performs an in-memory write/read round-trip against the selected original save; the normal Save Garage write path is then used.

- Normal selects catalogue garments with supported states; Rare also ranks game/mission or less-common evidence; Modded permits known costume/try-on garment hashes with clear warnings; Extreme adds more compatible roles and permits the engine's existing untested-state option. No same-slot clash bypass is enabled by the Studio.
- Lock pieces and regenerate, remove a piece, swap just one role, change density, view layer/colour/hash, compare with previous slot, and enter the full manual editor. Favorites, previous outfit records and the most recent prompt stay locally. JSON import is checked against the current save; exports contain hashes and states, not the full save. On iOS, copy the JSON if a browser download is unavailable.
- Automatic full decrypted backup of the previous local file is kept in Save Garage's existing local library before any outfit-editor write; an identical previous snapshot is reused. Existing original saves and the Preview 4 app are still separate. On encrypted or non-PS5 sources the backup is a decrypted copy, not a second encrypted transfer container.
- Reference images: local approximate central palette extraction only. No remote upload, API key, paid model, or claimed visual garment recognition. A full local vision/language model would need additional assets and memory benchmarks, so is not bundled. The typed garment description provides semantic categories.
- Colour matching uses exact catalogue variants and prefers game swatches/presets or thumbnail-derived colour where present, rather than relying only on labels or numeric indices. Conflicting label/swatch and missing colour data are displayed. A documented mislabeled body suit is not ranked as black. Nothing here guarantees the game's actual rendered colour; armour can revert to its active vest and masks may disappear.

## Development
The two very large upstream files are intentionally unmodified in Git to preserve the reference and avoid a huge duplicated diff; apply the small integration patch before bundling:
```sh
git apply --check ios_port/tools/smart-outfit.patch
git apply ios_port/tools/smart-outfit.patch
mkdir -p ios_port/src/garagemobile/upstream
cp -R engine ui vendor assets ios_port/src/garagemobile/upstream/
cp LICENSE NOTICE CREDITS.md ios_port/src/garagemobile/upstream/
python ios_port/tools/patch_ui.py ios_port/src/garagemobile/upstream/ui/app.js
PYTHONPATH=engine:tests:vendor python -m unittest test_smart_outfit test_modded_looks
```
CI runs these engine tests, the original regression tests, the real web UI on mobile-size viewports, and native simulator checks. Real PS5 rendering and the physical iPhone / LiveContainer remain an independent test. Never treat a native simulator or save round-trip as proof that the game keeps all outfit layers.

## Build 6 save fix
The studio now awaits the original save transaction, checks the exact saved slot from disk, and offers export only after verified completion. A generated preview is not a saved outfit. The chosen saved slot is not automatically equipped in the game. The synthetic HTTP test checks both characters, multiple writes, export bytes, and restart recovery.

## Build 7 — wardrobe integration
- Icon-only Smart Outfit entry inside the new Wardrobe header. The older direct-save entry is retired.
- Generate or refresh five outfits with ready-made themes, locked garments, colour and missing-piece warnings.
- Temporary preview reuses the original interactive 3D stage. No save edits during a preview; compare with the current draft or return to Studio. Missing 3D assets are reported rather than implied to be rendered.
- Wear explicitly commits to the Wardrobe store as one undoable edit. The original Write sheet chooses a slot, stages the draft, then the main Save edits action writes. Full save backup and verification remain in the engine. No user save is modified in tests.

## Build 8 — recover from interrupted local generation
- Studio's read-only generate/inspect/search now use idempotent request IDs, a short start request, and polling. If the initial response is lost, the client recovers the same result without starting duplicate work. Save / Write is not retried.
- Tested a deliberately lost HTTP request response and status response through the bundled browser. The local engine generated five suggestions per character against the user's supplied save in read-only testing; that save is not included in the repo or IPA.
- The native WKWebView smoke test now generates actual outfits from an enhanced synthetic fixture before running the existing save/export test. The native restore check matches the separately exposed Cash label and exact $750 value.
