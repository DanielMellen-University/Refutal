import sys

data = open(sys.argv[1], "rb").read()
if b"BUG!" in data:
    sys.stderr.write("invariant failed: input contains BUG!\n")
    sys.exit(1)
