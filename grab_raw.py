import sys, winio
h = winio.find_dosbox(); winio.capture(h).save(sys.argv[1])
