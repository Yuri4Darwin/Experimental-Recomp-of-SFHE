"""Portable subset of SharedObject values used by SD. No guest addresses on disk."""
import ctypes
import json
import os
import struct
import tempfile

class SaveRuntime:
    save_path = None
    debug_cheats = 0
    debug_gold = None

    def export_atom(self, atom, depth=0):
        if depth>32: raise ValueError('save nesting')
        if atom==1: return None
        if atom in (5,13): return atom==13
        p=atom&~7
        if atom&7==6: return ctypes.c_int32(atom).value>>3
        if atom&7==2: return self.string(p)
        if atom&7==7: return struct.unpack_from('<d',self.m,p)[0]
        if atom&7==1 and p in self.arrays:
            return [self.export_atom(x,depth+1) for x in self.arrays[p]]
        if atom&7==1 and p in self.dictionaries:
            return {k:self.export_atom(x,depth+1) for k,x in self.dictionaries[p].items()}
        raise ValueError(f'unsupported save atom {atom:#x}')

    def import_atom(self, value, depth=0):
        if depth>32: raise ValueError('save nesting')
        if value is None: return 1
        if isinstance(value,bool): return 13 if value else 5
        if isinstance(value,int) and -(1<<28)<=value<(1<<28):return (value<<3|6)&0xffffffff
        if isinstance(value,float):
            p=self.alloc(8)
            struct.pack_into('<d',self.m,p,value)
            return p|7
        if isinstance(value,str):return self.intern(value)|2
        if isinstance(value,list):
            p=self._display('Array')
            self.arrays[p]=[self.import_atom(x,depth+1) for x in value]
            return p|1
        if isinstance(value,dict):
            p=self._display('Object')
            self.obj[p]=('Object#host',256)
            self.dictionaries[p]={k:self.import_atom(x,depth+1) for k,x in value.items()}
            return p|1
        raise ValueError('unsupported save value')

    def read_save(self,key):
        if key!=('Extraction','/',False):raise ValueError('unknown save slot')
        path=self.save_path
        if path is not None and path.exists():
            if path.stat().st_size>1048576:raise ValueError('save too large')
            fields=json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(fields,dict) or fields.get('savedBefore') is not True:
                raise ValueError('invalid save')
            if self.debug_gold is not None:
                fields['gold'] = self.debug_gold
            return self.import_atom(fields)&~7
        return self.import_atom({})&~7

    def flush_save(self,shared):
        data=self.export_atom(self.save_data_by_id[shared]|1)
        path=self.save_path
        if path is None or self.debug_cheats or self.debug_gold is not None:
            self.session_snapshot=data
            return
        text=json.dumps(data,ensure_ascii=False,allow_nan=False)
        if len(text.encode())>1048576: raise ValueError('save too large')
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
            tmp.write(text.encode())
        try: os.replace(tmp.name,path)
        finally:
            if os.path.exists(tmp.name):os.unlink(tmp.name)
