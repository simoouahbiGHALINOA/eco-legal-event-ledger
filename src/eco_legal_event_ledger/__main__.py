"""Run a synthetic filing ledger example."""

import gc
import os
from tempfile import mkstemp

from . import EcoLegalEventLedgerStore


def main() -> None:
    descriptor, database = mkstemp(suffix=".sqlite")
    os.close(descriptor)
    try:
        store = EcoLegalEventLedgerStore(database)
        record = store.append({"kind": "filing", "status": "active"})
        print(record)
        print(f"verified={store.verify()}")
    finally:
        gc.collect()
        if os.path.exists(database):
            os.unlink(database)


if __name__ == "__main__":
    main()
