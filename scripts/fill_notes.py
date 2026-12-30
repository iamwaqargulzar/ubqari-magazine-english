"""Fill repeated boxes into page notes: `python scripts/fill_notes.py raw/notes-YYYY-MM/NN.txt < template`.

Template lines: `%%copy MONTH/NN.txt|English title start[|old=>new]` copies a whole entry, `%%line MONTH/NN.txt|line start`
one line, `%%sect MONTH/NN.txt|start|end` the lines from start up to (not including) end. See docs/monthly-workflow.md."""
import sys,re
out=[]
for l in sys.stdin.read().split('\n'):
    if l.startswith('%%sect '):  # FILE|START|END (END exclusive)
        f,a,z=l[7:].split('|'); L=open('raw/notes-'+f).read().split('\n')
        i=next(k for k,x in enumerate(L) if x.startswith(a)); j=next(k for k in range(i+1,len(L)) if L[k].startswith(z))
        out.append('\n'.join(L[i:j]).rstrip()); continue
    if l.startswith(('%%copy ','%%line ')):
        f,t,*subs=re.split(r'(?<! )\|(?! )',l[7:]); L=open('raw/notes-'+f).read().split('\n')
        if l.startswith('%%copy'):
            i=[k for k,x in enumerate(L) if x.startswith('@@ '+t)]; assert i,l; len(i)>1 and print('several, took last:',l); i=i[-1]
            j=i+1
            while j<len(L) and not re.match(r'@@ |=== ',L[j]): j+=1
            b='\n'.join(L[i:j]).rstrip()
        else:
            b=[x for x in L if x.startswith(t)]; assert b,l; b=b[0]
        for s in subs:
            a,c=s.split('=>'); assert a in b,(l,a); b=b.replace(a,c)
        out.append(b)
    else: out.append(l)
open(sys.argv[1],'w').write('\n'.join(out))
