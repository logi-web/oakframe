import sys
exec(open("patch_tenon.py").read())
sys.argv = ["composite_b.py", sys.argv[1]]
exec(open("composite_b.py").read())
