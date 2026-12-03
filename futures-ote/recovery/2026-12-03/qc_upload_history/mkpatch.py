import difflib, json, subprocess, sys, os
os.chdir('/home/claude/ruggytrader/alpha-terminal/futures-ote'); sys.path[:0]=['qc','.']
from at_stream import file_sha
files=sys.argv[1:]
out={"patch":{},"sha":{}}
for f in files:
    new=open('qc/cloud/'+f).read(); out["sha"][f]=file_sha(new)
    old=subprocess.run(['git','show',f'HEAD:futures-ote/qc/cloud/{f}'],capture_output=True,text=True,check=True).stdout
    a=old.split('\n'); b=new.split('\n')
    out["patch"][f]=[(i1,i2,b[j1:j2]) for tag,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes() if tag!='equal']
s=json.dumps(out,separators=(',',':')).replace(chr(92)*4+'u0020', chr(92)+'x5c'+chr(92)+'x5cu0020')
print(s)
