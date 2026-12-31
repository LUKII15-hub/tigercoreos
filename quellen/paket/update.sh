#!/bin/bash
# update.sh <version>: signed package -> small disc image TigerCoreOS-Update.iso (label TIGERUPDATE)
set -e; cd /home/claude/tigercore; echo "$1" > VERSION; ./sync.sh; bash upd2.sh 2>&1 | grep -iE 'Wrote|error|conflict' || true
rm -rf medium; mkdir -p medium/repo; cp rpm/x86_64/tigercore-branding-$1-1.x86_64.rpm medium/repo/; cp rpm/noarch/tigercore-daten-1-1.noarch.rpm medium/repo/
./in.sh env GNUPGHOME=/work/keys rpmsign --define '_gpg_name TigerCoreOS Updates' --addsign /work/medium/repo/tigercore-branding-$1-1.x86_64.rpm; ./in.sh rpm --import /work/rpm/tiger.key; ./in.sh rpm -K /work/medium/repo/tigercore-branding-$1-1.x86_64.rpm; ./in.sh createrepo_c -q /work/medium/repo
rm -f TigerCoreOS-Update.iso; xorriso -as mkisofs -quiet -o TigerCoreOS-Update.iso -V TIGERUPDATE -J -joliet-long -R medium 2>/dev/null; ls -la TigerCoreOS-Update.iso
