"""Starting gold applies once, including zero, and isolates saves."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from cheats import configure
from host import Air
from run import boot, resize

with TemporaryDirectory() as tmp:
    path = Path(tmp)/'progress.json'
    for raw, expected in [('0',0), ('123456',123456), ('99999999',99999999),
                          ('',None), ('-1',None), ('100000000',None), ('1.2',None), ('+1',None)]:
        air = Air()
        air.save_path = path
        original = b'{"savedBefore":true,"gold":17}'
        path.write_bytes(original)
        configure(air, '0', raw)
        assert air.debug_gold == expected
        slot = air.read_save(('Extraction','/',False))
        balance = air.export_atom(slot|1)['gold']
        assert balance == (17 if expected is None else expected)
        air.dictionaries[slot]['gold'] = air.import_atom(max(0,balance-10))
        air.save_data_by_id[1] = slot
        air.flush_save(1)
        if expected is None:
            assert json.loads(path.read_bytes())['gold']==7
        else:
            assert path.read_bytes()==original
            assert air.session_snapshot['gold']==max(0,balance-10)
print('Gold range and save isolation passed')
