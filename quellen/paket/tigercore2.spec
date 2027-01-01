Name: tigercore-branding
Version: @V@
Release: 1
Summary: TigerCoreOS Design, Logos und Crash-Bildschirm
License: GPL-2.0-or-later AND CC-BY-SA-4.0
Source0: tigercore2.tar.gz

Provides: system-logos = 100.99, redhat-logos = 100.99, rocky-logos = 100.99
Obsoletes: rocky-logos < 100.99
Provides: sddm-greeter-displayserver
Provides: system-backgrounds-kde = 45.0.0, system-backgrounds-compat = 45.0.0, desktop-backgrounds-kde = 45.0.0, desktop-backgrounds-compat = 45.0.0
Requires: tigercore-daten, python3, kbd, papirus-icon-theme, python3-gobject, wlroots, gtk3, vte291
AutoReqProv: no
%global __brp_mangle_shebangs %{nil}
%global __os_install_post %{nil}
%global debug_package %{nil}
%description
Design, Logos, Mauszeiger und Crash-Bildschirm von TigerCoreOS.
%install
mkdir -p %{buildroot}; tar -C %{buildroot} -xzf %{SOURCE0}
cd %{buildroot}; find . \( -type f -o -type l \) -printf '"/%%P"\n' | sed 's#^"/etc/\(.*\)"#%%config "/etc/\1"#' > %{_builddir}/files.lst
%files -f %{_builddir}/files.lst
%triggerin -- rocky-release
ln -sfn ../usr/lib/tigercore/os-release /etc/os-release
ln -sfn ../usr/lib/tigercore/system-release /etc/system-release
%post
if [ -f /boot/grub2/themes/tiger/theme.txt ]; then cp -f /usr/share/tigercore/grub/theme.txt /usr/share/tigercore/grub/leer_c.png /boot/grub2/themes/tiger/ || :; fi
/usr/libexec/tigercore-grub status >/dev/null 2>&1 || :
if grep -qs "menuentry 'Windows'" /boot/grub2/custom.cfg && ! grep -qs LOCAL /etc/adjtime; then timedatectl set-local-rtc 1 >/dev/null 2>&1 || :; fi
ln -sfn ../usr/lib/tigercore/os-release /etc/os-release
ln -sfn ../usr/lib/tigercore/system-release /etc/system-release
