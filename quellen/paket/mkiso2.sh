#!/bin/bash
set -e; cd /home/claude/tigercore; R=boot/work/root2; I=iso2; L=TIGERCORE27; COMP=${1:-"zstd -Xcompression-level 15"}
rm -rf $I; mkdir -p $I/{LiveOS,images/pxeboot,EFI/BOOT,boot/grub2/i386-pc,boot/grub2/fonts}
cp iso-boot2/vmlinuz iso-boot2/initrd.img $I/images/pxeboot/
du -sxB1 --exclude='initramfs-*' $R | cut -f1 > $I/LiveOS/groesse.txt
mksquashfs $R $I/LiveOS/squashfs.img -comp $COMP -b 1M -noappend -no-progress -wildcards -e 'proc/*' 'sys/*' 'dev/*' 'run/*' 'tmp/*' 'boot/initramfs-*' > sq.log; tail -3 sq.log | head -1
convert art/v6/1-Tiger.png -resize 1024x768^ -blur 0x6 -modulate 55 -gravity center -extent 1024x768 \( art/word.png -resize 460x \) -gravity north -geometry +0+110 -composite -interlace none -sampling-factor 4:4:4 -quality 92 $I/boot/grub2/bg.jpg
cp boot/work/root2/usr/share/grub/unicode.pf2 $I/boot/grub2/fonts/
cat > $I/EFI/BOOT/grub.cfg <<G
search --no-floppy --set=root -l '$L'
set timeout_style=hidden
set timeout=1
set default=0
insmod all_video
insmod font
if loadfont /boot/grub2/fonts/unicode.pf2; then
  set gfxmode=1024x768,auto
  set gfxpayload=keep
  insmod gfxterm
  insmod jpeg
  terminal_output gfxterm
  background_image /boot/grub2/bg.jpg
fi
set color_normal=black/black
set color_highlight=black/brown
set menu_color_normal=light-gray/black
set menu_color_highlight=black/brown
menuentry 'TigerCoreOS 27 starten' --class tigercore {
  linux /images/pxeboot/vmlinuz root=live:CDLABEL=$L rd.live.image rd.live.overlay.overlayfs=1 efi_pstore.pstore_disable=0 quiet rhgb splash loglevel=3 rd.systemd.show_status=false systemd.show_status=false rd.udev.log_level=3 udev.log_level=3 vt.global_cursor_default=0 vt.default_red=13,13,13,13,13,13,13,13,13,13,13,13,13,13,13,13 vt.default_grn=11,11,11,11,11,11,11,11,11,11,11,11,11,11,11,11 vt.default_blu=10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10 plymouth.use-simpledrm
  initrd /images/pxeboot/initrd.img
}
menuentry 'TigerCoreOS 27 - Einfache Grafik (bei schwarzem Bild)' --class tigercore {
  linux /images/pxeboot/vmlinuz root=live:CDLABEL=$L rd.live.image rd.live.overlay.overlayfs=1 nomodeset quiet rhgb splash loglevel=3 rd.systemd.show_status=false systemd.show_status=false rd.udev.log_level=3 udev.log_level=3 vt.global_cursor_default=0 vt.default_red=13,13,13,13,13,13,13,13,13,13,13,13,13,13,13,13 vt.default_grn=11,11,11,11,11,11,11,11,11,11,11,11,11,11,11,11 vt.default_blu=10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10 plymouth.use-simpledrm
  initrd /images/pxeboot/initrd.img
}
menuentry 'Neu starten' { reboot }
menuentry 'Ausschalten' { halt }
G
mkdir -p $I/EFI/BOOT/x86_64-efi; for m in jpeg png bitmap bitmap_scale bufio video video_fb video_colors font gfxterm gfxterm_background gfxmenu trig; do cp boot/usr/lib/grub/x86_64-efi/$m.mod $I/EFI/BOOT/x86_64-efi/ 2>/dev/null || true; done; cp boot/usr/lib/grub/x86_64-efi/*.lst $I/EFI/BOOT/x86_64-efi/
cp $I/EFI/BOOT/grub.cfg $I/boot/grub2/grub.cfg
E=$R/boot/efi/EFI; cp $E/rocky/shimx64.efi $I/EFI/BOOT/BOOTX64.EFI; cp $E/rocky/gcdx64.efi $I/EFI/BOOT/grubx64.efi; cp $E/rocky/mmx64.efi $I/EFI/BOOT/
rm -f $I/images/efiboot.img; truncate -s 12M $I/images/efiboot.img; mkfs.vfat -n EFI $I/images/efiboot.img >/dev/null; mcopy -s -i $I/images/efiboot.img $I/EFI ::/
G=$R/usr/lib/grub/i386-pc; cp $G/*.mod $G/*.lst $I/boot/grub2/i386-pc/
chroot $R grub2-mkimage -O i386-pc-eltorito -p /boot/grub2 -o /tmp/eltorito.img biosdisk iso9660 search search_label normal linux part_msdos part_gpt 
mv $R/tmp/eltorito.img $I/boot/grub2/eltorito.img
OUT=TigerCoreOS-27.iso; rm -f $OUT
xorriso -as mkisofs -o $OUT -V $L -J -joliet-long -R -iso-level 3 --grub2-mbr $G/boot_hybrid.img -partition_offset 16 -appended_part_as_gpt -append_partition 2 C12A7328-F81F-11D2-BA4B-00A0C93EC93B $I/images/efiboot.img -c boot.cat -b boot/grub2/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info -eltorito-alt-boot -e --interval:appended_partition_2:all:: -no-emul-boot $I 2>&1 | tail -3
ls -lh $OUT
