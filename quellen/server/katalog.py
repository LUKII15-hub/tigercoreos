"""writes overlay2/usr/share/tigercore/server.json: every server kind Tiger-Server knows (checked against the official instructions)"""
import json
S = []
MCE = dict(EULA="TRUE", UID="0", GID="0", MOTD="TigerCoreOS Server")
def a(id, name, text, art, icon, ports="", image="", vol="", env={}, **k):
    S.append(dict(id=id, name=name, text=text, art=art, icon=icon, ports=ports.split(), image=image, vol=vol.split(), env=env, **k))
a("desk", "Server-Desktop", "", "", "tiger-server", "8070/tcp", dir="")
# ---- games
G = "Spiele"
a("mc", "Minecraft", "Die normale Java Edition. Spielt zusammen auf eurer Welt.", G, "minecraft", "25565/tcp", dir="minecraft", mc=1, ram=1)
a("paper", "Minecraft Paper", "Java Edition, sehr schnell und mit Plugins.", G, "minecraft-launcher", "25565/tcp", "docker.io/itzg/minecraft-server:latest", "/data", {**MCE, "TYPE": "PAPER", "MEMORY": "{ram}G"}, mc=1, ram=1, gb=2, tipp="Plugins kommen in den Ordner plugins.")
a("purpur", "Minecraft Purpur", "Wie Paper, mit noch mehr lustigen Einstellungen.", G, "minecraft-launcher", "25565/tcp", "docker.io/itzg/minecraft-server:latest", "/data", {**MCE, "TYPE": "PURPUR", "MEMORY": "{ram}G"}, mc=1, ram=1, gb=2, tipp="Plugins kommen in den Ordner plugins.")
a("fabric", "Minecraft Fabric", "Java Edition mit Mods für Fabric.", G, "minecraft", "25565/tcp", "docker.io/itzg/minecraft-server:latest", "/data", {**MCE, "TYPE": "FABRIC", "MEMORY": "{ram}G"}, mc=1, ram=1, gb=2, tipp="Mods kommen in den Ordner mods.")
a("quilt", "Minecraft Quilt", "Java Edition mit Mods für Quilt.", G, "minecraft", "25565/tcp", "docker.io/itzg/minecraft-server:latest", "/data", {**MCE, "TYPE": "QUILT", "MEMORY": "{ram}G"}, mc=1, ram=1, gb=2, tipp="Mods kommen in den Ordner mods.")
a("bedrock", "Minecraft Bedrock", "Für Handy, Konsole und Windows-Version.", G, "minecraft-pi", "19132/tcp 7551/udp 19140-19155/udp", "docker.io/itzg/minecraft-bedrock-server:latest", "/data", dict(EULA="TRUE", UID="0", GID="0", SERVER_NAME="TigerCoreOS", SERVER_UDP_PORTS="19140-19155"), mc=1, net="host", gb=1)
a("luanti", "Luanti", "Freie Klötzchenwelt mit tausenden Mods.", G, "minetest", "30000/udp", "ghcr.io/luanti-org/luanti:latest", "/var/lib/minetest", uid=30000, gb=1, args=["--gameid", "minetest_game", "--config", "/etc/minetest/minetest.conf", "--world", "/var/lib/minetest/.minetest/worlds/tiger"], zip=["https://github.com/luanti-org/minetest_game/archive/refs/heads/master.zip", ".minetest/games/minetest_game"])
a("terraria", "Terraria", "Graben, bauen und Bosse besiegen.", G, "terraria", "7777/tcp", "docker.io/ryshe/terraria:latest", "/root/.local/share/Terraria/Worlds", args=["-world", "/root/.local/share/Terraria/Worlds/Tiger.wld", "-autocreate", "2"], tty=1, gb=1, tipp="Beim ersten Start steht unten ein Code. Damit wirst du Chef auf dem Server.")
a("factorio", "Factorio", "Zusammen eine riesige Fabrik bauen.", G, "factorio", "34197/udp", "docker.io/factoriotools/factorio:stable", "/factorio", uid=845, gb=3, files={"config/server-settings.json": json.dumps(dict(name="TigerCoreOS", description="", tags=[], max_players=8, visibility=dict(public=False, lan=True), username="", password="", token="", game_password="", require_user_verification=True, autosave_interval=10, autosave_slots=5), indent=2)})
a("valheim", "Valheim", "Wikinger-Abenteuer für bis zu 10 Freunde.", G, "valheim", "2456-2457/udp", "ghcr.io/community-valheim-tools/valheim-server:latest", "/config /opt/valheim", dict(SERVER_NAME="TigerCoreOS", WORLD_NAME="Tiger", SERVER_PASS="{pw}", SERVER_PUBLIC="false"), gb=5)
a("satisfactory", "Satisfactory", "Fabriken in 3D bauen. Braucht viel RAM.", G, "satisfactory", "7777/tcp 7777/udp 8888/tcp", "docker.io/robtme/satisfactory-server:latest", "/config", dict(MAXPLAYERS="4"), gb=12, need=8, tipp="Im Spiel beim Server-Manager die Adresse eingeben und den Server übernehmen.")
a("palworld", "Palworld", "Monster fangen und Basen bauen. Braucht sehr viel RAM.", G, "applications-games", "8211/udp", "docker.io/thijsvanloef/palworld-server-docker:latest", "/palworld", dict(PUID="1000", PGID="1000", PORT="8211", PLAYERS="8", SERVER_PASSWORD="{pw}", ADMIN_PASSWORD="{pw}", COMMUNITY="false", SERVER_NAME="TigerCoreOS"), gb=8, need=16)
a("corekeeper", "Core Keeper", "Höhlen erkunden und Schätze finden.", G, "applications-games", "", "docker.io/escaping/core-keeper-dedicated:latest", "/home/steam/core-keeper-data /home/steam/core-keeper-dedicated", dict(WORLD_NAME="Tiger", MAX_PLAYERS="8"), gb=3, tipp="Zum Mitspielen brauchst du die Game-ID. Sie steht unten in der Anzeige.")
a("veloren", "Veloren", "Freies Abenteuer in einer Klötzchenwelt.", G, "veloren", "14004-14005/tcp 14006/udp", "registry.gitlab.com/veloren/veloren/server-cli:weekly", "/opt/userdata", tty=1, gb=3)
a("scribble", "Malen und Raten", "Einer malt, die anderen raten. Geht im Browser.", G, "krita", "8083/tcp>8080", "docker.io/biosmarcel/scribble.rs:latest", env=dict(PORT="8080"), web=1)
# ---- talk
R = "Reden"
a("mumble", "Mumble", "Glasklar reden beim Zocken, ganz ohne Firma.", R, "mumble", "64738/tcp 64738/udp", "docker.io/mumblevoip/mumble-server:latest", "/data", dict(MUMBLE_SUPERUSER_PASSWORD="{pw}", MUMBLE_CONFIG_WELCOMETEXT="Willkommen auf TigerCoreOS"), user="SuperUser")
a("ts3", "TeamSpeak 3", "Der Klassiker zum Reden.", R, "teamspeak3", "9987/udp 30033/tcp", "docker.io/library/teamspeak:latest", "/var/ts3server", dict(TS3SERVER_LICENSE="accept"), frage="Für TeamSpeak gelten eigene Regeln (Lizenz). Du findest sie auf teamspeak.com. Bist du einverstanden?", tipp="Beim ersten Start steht unten ein Schlüssel (token). Damit wirst du Admin.")
a("ts6", "TeamSpeak 6", "Das neue TeamSpeak.", R, "com.teamspeak.TeamSpeak", "9987/udp 30033/tcp", "docker.io/teamspeaksystems/teamspeak6-server:latest", "/var/tsserver", dict(TSSERVER_LICENSE_ACCEPTED="accept"), frage="Für TeamSpeak gelten eigene Regeln (Lizenz). Du findest sie auf teamspeak.com. Bist du einverstanden?", tipp="Beim ersten Start steht unten ein Schlüssel (privilege key). Damit wirst du Admin.", u=1)
a("ntfy", "Ntfy", "Schickt Nachrichten an dein Handy.", R, "preferences-system-notifications", "8088/tcp>80", "docker.io/binwiederhier/ntfy:latest", "/var/cache/ntfy", args=["serve", "--cache-file", "/var/cache/ntfy/cache.db"], web=1)
# ---- files and media
M = "Dateien und Medien"
a("file", "Dateien teilen", "Dateien vom Handy oder anderen PC holen und schicken.", M, "folder-publicshare", "8090/tcp", dir="geteilt", web=1, user="tiger")
a("nextcloud", "Nextcloud", "Deine eigene Cloud für Dateien, Bilder und Kalender.", M, "nextcloud", "8087/tcp>80", "docker.io/library/nextcloud:stable", "/var/www/html", dict(SQLITE_DATABASE="nextcloud", NEXTCLOUD_ADMIN_USER="tiger", NEXTCLOUD_ADMIN_PASSWORD="{pw}", NEXTCLOUD_TRUSTED_DOMAINS="localhost {ip}"), user="tiger", web=1, gb=2)
a("jellyfin", "Jellyfin", "Eigene Filme und Serien auf Fernseher und Handy.", M, "jellyfin", "8096/tcp", "docker.io/jellyfin/jellyfin:latest", "/config /cache /media", web=1, konto=1, gb=2, tipp="Filme kommen in den Ordner media.")
a("navidrome", "Navidrome", "Deine Musik überall hören.", M, "multimedia-audio-player", "4533/tcp", "docker.io/deluan/navidrome:latest", "/data /music", web=1, konto=1, tipp="Musik kommt in den Ordner music.")
a("audiobook", "Audiobookshelf", "Hörbücher und Podcasts.", M, "audio-headphones", "13378/tcp>80", "ghcr.io/advplyr/audiobookshelf:latest", "/audiobooks /podcasts /metadata /config", web=1, konto=1, tipp="Hörbücher kommen in den Ordner audiobooks.")
a("kavita", "Kavita", "Comics, Mangas und Bücher lesen.", M, "calibre-gui", "5000/tcp", "docker.io/jvmilazz0/kavita:latest", "/kavita/config /books", web=1, konto=1, tipp="Bücher kommen in den Ordner books.")
a("photoprism", "PhotoPrism", "Alle Fotos schön sortiert.", M, "multimedia-photo-viewer", "2342/tcp", "docker.io/photoprism/photoprism:latest", "/photoprism/originals /photoprism/storage", dict(PHOTOPRISM_ADMIN_USER="tiger", PHOTOPRISM_ADMIN_PASSWORD="{pw}", PHOTOPRISM_AUTH_MODE="password", PHOTOPRISM_DATABASE_DRIVER="sqlite", PHOTOPRISM_DISABLE_TLS="true", PHOTOPRISM_DEFAULT_TLS="false", PHOTOPRISM_DEFAULT_LOCALE="de", PHOTOPRISM_SITE_URL="http://{ip}:2342/"), user="tiger", web=1, gb=3, need=4, tipp="Fotos kommen in den Ordner originals.")
a("syncthing", "Syncthing", "Ordner auf allen Geräten gleich halten.", M, "syncthing", "22000/tcp 22000/udp @8384/tcp", "docker.io/syncthing/syncthing:latest", "/var/syncthing", dict(PUID="0", PGID="0"), web=1, lokal=1)
# ---- together
Z = "Zusammen arbeiten"
a("etherpad", "Etherpad", "Alle schreiben gleichzeitig am selben Text.", Z, "accessories-text-editor", "9001/tcp", "docker.io/etherpad/etherpad:latest", "/opt/etherpad-lite/var", uid=5001, web=1)
a("excalidraw", "Excalidraw", "Zeichnen und Skizzen im Browser.", Z, "excalidraw", "8082/tcp>80", "docker.io/excalidraw/excalidraw:latest", web=1)
a("drawio", "Draw.io", "Diagramme und Pläne malen.", Z, "drawio", "8081/tcp>8080", "docker.io/jgraph/drawio:latest", web=1, gb=1)
a("vikunja", "Vikunja", "Aufgaben und Hausaufgaben planen.", Z, "x-office-calendar", "3456/tcp", "docker.io/vikunja/vikunja:latest", "/db /app/vikunja/files", dict(VIKUNJA_SERVICE_PUBLICURL="http://{ip}:3456/"), uid=1000, web=1, konto=1)
a("memos", "Memos", "Schnelle Notizen wie ein Tagebuch.", Z, "accessories-notes", "5230/tcp", "docker.io/neosmemo/memos:stable", "/var/opt/memos", web=1, konto=1)
# ---- code
C = "Programmieren"
a("web", "Webseite", "Zeigt deine eigene Webseite im Heimnetz.", C, "applications-internet", "8080/tcp", dir="webseite", web=1)
a("php", "Webseite mit PHP", "Webseiten, die rechnen und speichern können.", C, "phpstorm", "8086/tcp>80", "docker.io/library/php:apache", "/var/www/html", web=1, files={"html/index.php": "<!doctype html>\n<html lang=\"de\">\n<meta charset=\"utf-8\">\n<title>Meine PHP-Seite</title>\n<h1>Hallo!</h1>\n<p>Es ist <?= date('H:i') ?> Uhr (Weltzeit).</p>\n</html>\n"})
a("gitea", "Gitea", "Dein eigenes Zuhause für Code.", C, "git-gui", "3100/tcp>3000 2222/tcp", "docker.io/gitea/gitea:latest-rootless", "/var/lib/gitea /etc/gitea", {"GITEA__server__ROOT_URL": "http://{ip}:3100/"}, uid=1000, web=1, konto=1)
a("code", "Code-Server", "VS Code im Browser, von überall programmieren.", C, "visual-studio-code", "8089/tcp>8080", "docker.io/codercom/code-server:latest", "/home/coder/project /home/coder/.local /home/coder/.config", dict(PASSWORD="{pw}"), uid=1000, web=1, gb=1)
a("nodered", "Node-RED", "Programmieren mit Kästchen und Linien.", C, "node-red-icon", "@1880/tcp", "docker.io/nodered/node-red:latest", "/data", uid=1000, web=1, lokal=1, gb=1)
a("mariadb", "MariaDB", "Datenbank für eigene Programme und Plugins.", C, "phpmyadmin", "@3306/tcp", "docker.io/library/mariadb:lts", "/var/lib/mysql", dict(MARIADB_ROOT_PASSWORD="{pw}", MARIADB_DATABASE="tiger"), user="root", lokal=1, gb=1)
a("postgres", "PostgreSQL", "Die starke Datenbank für Profis.", C, "navicat-postgresql", "@5432/tcp", "docker.io/library/postgres:17", "/var/lib/postgresql/data", dict(POSTGRES_PASSWORD="{pw}"), user="postgres", lokal=1, gb=1)
# ---- tools
W = "Werkzeuge"
a("kuma", "Uptime Kuma", "Zeigt, ob deine Server und Seiten laufen.", W, "utilities-system-monitor", "3001/tcp", "docker.io/louislam/uptime-kuma:2", "/app/data", web=1, konto=1, gb=1)
a("speed", "Speedtest", "Misst, wie schnell euer WLAN zu Hause ist.", W, "blackmagicraw-speedtest", "3000/tcp", "docker.io/openspeedtest/latest:latest", web=1)
a("hass", "Home Assistant", "Steuert Lampen, Steckdosen und Sensoren.", W, "user-home", "8123/tcp", "ghcr.io/home-assistant/home-assistant:stable", "/config", dict(TZ="Europe/Berlin"), web=1, konto=1, gb=3)
a("ittools", "IT-Tools", "Über 80 kleine Helfer für Technik-Fans.", W, "applications-utilities", "8084/tcp>80", "ghcr.io/corentinth/it-tools:latest", web=1)
a("cyberchef", "CyberChef", "Geheimschriften bauen und knacken.", W, "tiger-geheim", "8085/tcp>8080", "ghcr.io/gchq/cyberchef:latest", web=1)
ids = [s["id"] for s in S]; assert len(ids) == len(set(ids))
json.dump(S, open("overlay2/usr/share/tigercore/server.json", "w"), ensure_ascii=False, indent=1); print(len(S) - 1, "Server")
