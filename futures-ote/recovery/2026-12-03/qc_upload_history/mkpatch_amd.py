"""Patch relative to the last uploaded snapshot (/home/claude/work/uploaded); then snapshot is NOT updated (call --commit after verify)."""
import difflib, json, sys, os
sys.path[:0]=['/home/claude/ruggytrader/alpha-terminal/futures-ote/qc','/home/claude/ruggytrader/alpha-terminal/futures-ote']
from at_stream import file_sha
C='/home/claude/ruggytrader/alpha-terminal/futures-ote/qc/cloud_amd/'; U='/home/claude/work/uploaded_amd/'
if sys.argv[1]=='--commit':
    import shutil
    for f in os.listdir(C):
        if f.endswith('.py'): shutil.copy(C+f, U+f)
    print('snapshot updated'); sys.exit()
out={"patch":{},"sha":{}}
for f in sorted(os.listdir(C)):
    if not f.endswith('.py'): continue
    new=open(C+f).read(); old=open(U+f).read() if os.path.exists(U+f) else ''
    if new==old: continue
    out["sha"][f]=file_sha(new)
    a=old.split('\n'); b=new.split('\n')
    out["patch"][f]=[(i1,i2,b[j1:j2]) for tag,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes() if tag!='equal']
print(json.dumps(out,separators=(',',':')).replace(chr(92)*4+'u0020', chr(92)+'x5c'+chr(92)+'x5cu0020'))
