"""Generate made-up input and expected output; never use a player's save."""
from pathlib import Path
import sys

from test_platforms import money_jsav
import money
import savedit

out = Path(sys.argv[1])
raw = money_jsav()
cash = next(x for x in money.scan(raw)["items"] if x["kind"] == "cash")
assert cash["value"] == 500
change = {"inv": cash["inv"], "idx": cash["idx"], "value": 500, "newValue": 750}
updated, _ = savedit.apply(raw, {"money": [change]})
updated = money.repad(updated)
assert updated != raw
assert next(x for x in money.scan(updated)["items"] if x["kind"] == "cash")["value"] == 750
(out / "simulator_fixture.bin").write_bytes(raw)
(out / "simulator_expected.bin").write_bytes(updated)
