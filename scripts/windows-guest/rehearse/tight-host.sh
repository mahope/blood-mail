# The machine of rehearse-tight.sh: that of host.sh, but the disks are real ones with an end, and the programs are the real ones for Linux.
# Read by run.sh. The disks SLOW and SMALL are there already.
. "$here/rehearse/host.sh"
stick() {
    mkdir -p home disks; cat "$here/rehearse/tight.ps1" >> files/large.ps1
    # The guest compares its own files with these after a fault.
    (cd files && find . -type f ! -name sums.txt ! -name failed.txt -printf '%P\n' | sort | xargs -d '\n' sha256sum) > sums.txt; cp sums.txt files/
}
install_windows() { tell "SEEN this is a rehearsal, with the real programs for Linux"; }
# The large store is not there two times.
make_disks() { mkdir -p disks/OUT disks/BIG; if [ "$what" = C ]; then ln big.db disks/BIG/big.db; fi; }
choose_disks() { extra=(); }
