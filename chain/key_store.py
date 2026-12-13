"""Windows DPAPI storage for newly generated test-only seeds, outside the project.
Never invoke 'read' interactively: its stdout is a private child-process pipe.
"""
import ctypes, json, os, pathlib, sys
from ctypes import wintypes

PATH=pathlib.Path(os.environ['LOCALAPPDATA'])/'OrcaReplenishmentTestnet'/'task-b57298-identities.dpapi'
class Blob(ctypes.Structure):
    _fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_byte))]
def transform(data,decrypt=False):
    buf=ctypes.create_string_buffer(data);src=Blob(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_byte)));out=Blob()
    func=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    ok=func(ctypes.byref(src),None,None,None,None,1,ctypes.byref(out))
    if not ok:raise ctypes.WinError()
    try:return ctypes.string_at(out.pbData,out.cbData)
    finally:ctypes.windll.kernel32.LocalFree(out.pbData)
if __name__=='__main__':
    if sys.argv[1]=='write':
        if PATH.exists():raise RuntimeError('Refusing to overwrite existing test-only identity store')
        data=sys.stdin.buffer.read();json.loads(data);PATH.parent.mkdir(parents=True,exist_ok=True);PATH.write_bytes(transform(data))
        print('Test-only identity store created with current-user DPAPI protection')
    elif sys.argv[1]=='read':sys.stdout.buffer.write(transform(PATH.read_bytes(),True))
    elif sys.argv[1]=='exists':print(json.dumps({'exists':PATH.exists(),'protection':'Windows current-user DPAPI','outsideProject':True}))
    else:raise ValueError('unknown action')
