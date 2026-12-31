Name: tigercore-daten
Version: 1
Release: 1
Summary: Schriften und Hintergrundbilder von TigerCoreOS
License: OFL-1.1 AND CC-BY-SA-4.0
BuildArch: noarch
Source0: tigercoredaten.tar.gz
AutoReqProv: no
Conflicts: tigercore-branding < 27.1.4
%global __os_install_post %{nil}
%description
Schriften und Hintergrundbilder von TigerCoreOS.
%install
mkdir -p %{buildroot}; tar -C %{buildroot} -xzf %{SOURCE0}
%files
/usr/share/fonts/tigercore
/usr/share/licenses/tigercore-fonts
/usr/share/tigercore/wallpapers
/usr/share/tigercore/geheim
/usr/share/tigercore/wallpaper.png
