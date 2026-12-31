#!/bin/bash
# sources -> overlay2, icons and pictures included; $1=test: copy into the builder as well
cd /home/claude/tigercore; cp bin/tiger-* bin/crashtest overlay2/usr/bin/; cp bin/run-shell overlay2/usr/libexec/tigercore-shell-run; cp shell/*.py overlay2/usr/share/tigercore/shell/; cp wm/tigerwm overlay2/usr/bin/; cp desktop/*.desktop overlay2/usr/share/applications/
I=overlay2/usr/share/icons/hicolor
if [ art/v6/icons.py -nt $I/scalable/apps/tiger-update.svg ]; then (cd art/v6 && python3 icons.py); mkdir -p $I/scalable/apps; cp art/v6/icons/*.svg $I/scalable/apps/; for z in 64 128 256; do mkdir -p $I/${z}x$z/apps; for f in art/v6/icons/*.svg; do rsvg-convert -w $z $f -o $I/${z}x$z/apps/$(basename $f .svg).png; done; done; fi
for z in 16 22 24 32 48 64; do cp art/v6/icons/application-x-executable.svg overlay2/usr/share/icons/TigerIcons/$z/mimetypes/; done
S=overlayf/usr/share/tigercore; if [ art/v6/1-Tiger.png -nt $S/wallpaper.png ]; then rm -f $S/wallpapers/*; cp art/v6/1-Tiger.png $S/wallpaper.png; cp art/v6/[2-6]-*.png $S/wallpapers/; ln -s ../wallpaper.png $S/wallpapers/1-Tiger.png; fi
[ "$1" = test ] && { cp -a overlay2/usr/share/{tigercore,icons,applications} boot/usr/share/; cp overlay2/usr/bin/tiger* boot/usr/bin/; ./in.sh gtk-update-icon-cache -q -f /usr/share/icons/hicolor; }; true
