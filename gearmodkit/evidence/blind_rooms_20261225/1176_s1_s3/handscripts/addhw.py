import sys
# addhw.py stage | needed | given | by hand | min | fix  -> append a HANDWORK row
open('/home/claude/room1176/work/HANDWORK.md','a').write('| '+' | '.join(a.replace('|','/') for a in sys.argv[1:7])+' |\n')
