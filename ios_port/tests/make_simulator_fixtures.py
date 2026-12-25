"""Generate made-up input and expected output; never use a player's save."""
from pathlib import Path
import sys

from test_smart_outfit import FullSaveIntegration
from test_platforms import jsav_like
import featurelib as fl
import synth
import money
import savedit

out = Path(sys.argv[1])
base = FullSaveIntegration().raw()
# Combine the existing synthetic two-character inventories with the synthetic
# bank/cash rows. Match list indices and parent GUIDs, never use a real save.
sections = synth.sections(base)
inv = fl.payload(fl.Save(base).text(money.SEC_INV), money.SEC_INV)
lucia = inv['$0x789bdd41'][0]
main = lucia[money.K_MAIN]
parents = lucia[money.K_PARENTS]['$data']
offset = len(parents)
parents.extend([101,102])
rows = [(101,0,money.joaat('bank_checking'),money.joaat('slotid_banks'),1),
        (102,offset,money.CHECKING_BOXES[0][0],money.BOX_SLOT,1),
        (200,offset+1,money.MONEY_CAT,money.CHECKING_BOXES[0][1],15000),
        (201,0,money.MONEY_CAT,money.CASH_SLOT,500)]
row_offset=len(main[money.K_GUID]['$data'])
for i,key in enumerate((money.K_GUID,money.K_PARENT,money.K_ITEM,money.K_SLOT,money.K_QTY)):
    main[key]['$data'].extend(r[i] for r in rows)
main[money.K_FLAG].extend([False]*len(rows))
lucia[money.K_ITEMS]['$data'].extend(((row_offset+i)<<4)|1 for i in range(len(rows)))
sections[money.SEC_INV]=synth.code_section(money.SEC_INV,inv)
def binary(x):return x.encode() if isinstance(x,str) else x
raw=jsav_like([(h,binary(x)) for h,x in sections.items() if h!=money.SEC_LEDGER],[(money.SEC_LEDGER,binary(sections[money.SEC_LEDGER]))])
cash = next(x for x in money.scan(raw)["items"] if x["kind"] == "cash")
assert cash["value"] == 500
change = {"inv": cash["inv"], "idx": cash["idx"], "value": 500, "newValue": 750}
updated, _ = savedit.apply(raw, {"money": [change]})
updated = money.repad(updated)
assert updated != raw
assert next(x for x in money.scan(updated)["items"] if x["kind"] == "cash")["value"] == 750
(out / "simulator_fixture.bin").write_bytes(raw)
(out / "simulator_expected.bin").write_bytes(updated)
