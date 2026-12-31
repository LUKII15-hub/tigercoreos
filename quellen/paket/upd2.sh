cd /home/claude/tigercore; V=$(cat VERSION); sed -i "s/^BUILD_ID=.*/BUILD_ID=\"$V\"/" overlay2/usr/lib/tigercore/os-release; sed "s/@V@/$V/" rpm/tigercore2.spec > rpm/tc.spec; tar -C overlay2 -czf rpm/tigercore2.tar.gz .
./in.sh rpmbuild --define '_topdir /tmp/rb' --define '_sourcedir /work/rpm' --define '_rpmdir /work/rpm' -bb /work/rpm/tc.spec </dev/null 2>&1 | grep -iE '^error|Wrote|    '
R=boot/work/root2; for m in proc sys dev; do mountpoint -q $R/$m || mount --bind /$m $R/$m; done
cp rpm/x86_64/tigercore-branding-$V-1.x86_64.rpm $R/tmp/t.rpm
if chroot $R rpm -q tigercore-branding >/dev/null; then cp rpm/noarch/tigercore-daten-1-1.noarch.rpm $R/tmp/f.rpm; chroot $R rpm -U --force --nosignature /tmp/t.rpm /tmp/f.rpm; rm $R/tmp/f.rpm; else ./in.sh dnf -y $(cat dnfopt2) --nogpgcheck --allowerasing install /work/rpm/x86_64/tigercore-branding-$V-1.x86_64.rpm /work/rpm/noarch/tigercore-daten-1-1.noarch.rpm </dev/null 2>&1 | tail -14; fi
rm $R/tmp/t.rpm; chroot $R glib-compile-schemas /usr/share/glib-2.0/schemas; chroot $R gtk-update-icon-cache -q -f /usr/share/icons/hicolor; chroot $R update-desktop-database -q
