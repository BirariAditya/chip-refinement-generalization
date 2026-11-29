#!/usr/bin/env bash
for d in superblue1 superblue3 superblue5; do
  [ -d ~/work/benchmark/$d ] || python3 -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); z.extractall(sys.argv[2],[n for n in z.namelist() if n.startswith(sys.argv[3]+\"/\")])" ~/work/downloads/iccad2015.ot.zip ~/work/benchmark $d
  echo "$(date -Is) start $d"; ~/work/run_e1.sh $d; echo "$(date -Is) end $d rc=$?"
done
