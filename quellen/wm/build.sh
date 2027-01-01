cd /work/wm; mkdir -p gen; P=/usr/share/wayland-protocols
for f in $(find $P -name '*.xml'); do b=$(basename $f .xml); [ -e gen/$b-protocol.h ] || wayland-scanner server-header $f gen/$b-protocol.h; done
[ -e gen/wlr-layer-shell-unstable-v1-protocol.h ] || true
gcc -O3 -march=x86-64-v3 -std=gnu11 -Wall -Wno-misleading-indentation -Wno-unused-function -Igen -o tigerwm tigerwm.c $(pkg-config --cflags --libs wlroots-0.18 pixman-1 wayland-server xkbcommon cairo pangocairo libinput xcb xcb-icccm libdrm) -lm
wayland-scanner client-header proto/wlr-screencopy-unstable-v1.xml gen/wlr-screencopy-client.h; wayland-scanner private-code proto/wlr-screencopy-unstable-v1.xml gen/wlr-screencopy.c
gcc -O2 -Wall -Wno-misleading-indentation -Igen -o tiger-shot tiger-shot.c gen/wlr-screencopy.c $(pkg-config --cflags --libs wayland-client cairo)
