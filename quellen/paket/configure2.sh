#!/bin/bash
set -e; cd /home/claude/tigercore; R=boot/work/root2
for x in tmp/.X11-unix etc/machine-id run; do if mountpoint -q $R/$x; then echo "noch eingehängt: $x"; exit 1; fi; done
for m in proc sys dev; do mountpoint -q $R/$m || mount --bind /$m $R/$m; done
KV=$(ls $R/lib/modules | head -1)
echo 'LANG=de_DE.UTF-8' > $R/etc/locale.conf; printf 'KEYMAP=de\nFONT=eurlatgr\n' > $R/etc/vconsole.conf; ln -sfn ../usr/share/zoneinfo/Europe/Berlin $R/etc/localtime; echo tigercore > $R/etc/hostname
mkdir -p $R/etc/X11/xorg.conf.d; printf 'Section "InputClass"\n Identifier "system-keyboard"\n MatchIsKeyboard "on"\n Option "XkbLayout" "de"\nEndSection\n' > $R/etc/X11/xorg.conf.d/00-keyboard.conf
sed -i 's/^livesys_session=.*/livesys_session=""/' $R/etc/sysconfig/livesys
sed -i 's/^Name=.*/Name=TigerCoreOS installieren/;/^Name\[/d;/^GenericName/d;s/^Comment=.*/Comment=TigerCoreOS fest auf diesen PC installieren/;/^Comment\[/d;s/^Icon=.*/Icon=tigercore/' $R/usr/share/applications/liveinst.desktop
mkdir -p $R/usr/share/icons/default; printf '[Icon Theme]\nInherits=TigerCore\n' > $R/usr/share/icons/default/index.theme
{ for c in 00d0b0a 1ff4a1c 29ccc65 3ff7a18 46fa8dc 5d48bd0 66cc7c0 7f6ece4 8b09a8c 9ff7a5c Ab6e07f Bffb050 C92c1ee De6abe2 E92dcd6 Fffffff; do printf '\033]P%s' $c; done; printf '\033[2J\033[HTigerCoreOS 27 \\n \\l\n\n'; } > $R/etc/issue # text consoles get readable colours; # P7f6ece4
chroot $R systemctl preset-all >/dev/null 2>&1 || true
chroot $R systemctl enable sddm tuned tuned-ppd tigercore-update-check.timer livesys livesys-late NetworkManager bluetooth firewalld chronyd tigercore-panic-check tigercore-flathub qemu-guest-agent vmtoolsd >/dev/null 2>&1 || true
chroot $R systemctl disable kdump rpc-statd-notify >/dev/null 2>&1 || true
chroot $R systemctl set-default graphical.target
chroot $R systemctl mask getty@tty1.service >/dev/null 2>&1 || true
chroot $R rpm --import /etc/pki/rpm-gpg/RPM-GPG-KEY-TigerCoreOS
chroot $R passwd -l root >/dev/null
chroot $R plymouth-set-default-theme tigercore
chroot $R gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
rm -f $R/boot/loader/entries/* $R/etc/resolv.conf $R/etc/dnf/protected.d/none; : > $R/etc/machine-id
rm -rf $R/var/cache/dnf/* $R/var/lib/dnf/repos $R/var/log/{dnf*,anaconda,hawkey.log} $R/tmp/* $R/root/.bash_history
chroot $R dracut --no-hostonly --force --kver $KV --add "dmsquash-live plymouth" --omit "nfs iscsi multipath fcoe" --add-drivers "squashfs overlay loop isofs uas usb-storage sr_mod virtio_blk virtio_scsi virtio_gpu vmwgfx hyperv_drm bochs qxl" --compress "zstd -10" /boot/initramfs-live.img 2>&1 | grep -iE 'error|fail' || true
mkdir -p iso-boot2; mv $R/boot/initramfs-live.img iso-boot2/initrd.img; cp $R/boot/vmlinuz-$KV iso-boot2/vmlinuz
echo -n > $R/etc/machine-id
sed -i -e /max_parallel_downloads/d -e /fastestmirror/d $R/etc/dnf/dnf.conf; printf "max_parallel_downloads=20\nfastestmirror=True\n" >> $R/etc/dnf/dnf.conf # faster updates
umount $R/dev $R/sys $R/proc
chroot $R setfiles -F -e /proc -e /sys -e /dev /etc/selinux/targeted/contexts/files/file_contexts / 2>&1 | tail -3
sed -i -e /skip_if_unavailable/d -e "s/^enabled=1/enabled=1\nskip_if_unavailable=True/" $R/etc/yum.repos.d/epel*.repo # extra shelf: may be offline without breaking updates
