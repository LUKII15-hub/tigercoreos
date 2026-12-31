import QtQuick
Rectangle {
    id: root; width: 1280; height: 800; color: "#0d0b0a"
    property int user: Math.max(0, userModel.lastIndex)
    property string userName: userModel.count > 0 && list.currentItem ? list.currentItem.login : field.text
    property bool busy: false
    property bool open: false
    property bool pad: !guest
    property bool guest: userName === "liveuser"
    function wake() { if (!open) { open = true; pass.forceActiveFocus() } idle.restart() }
    Timer { id: off; property int what: 0; interval: 380; onTriggered: what ? sddm.powerOff() : sddm.reboot() }
    Timer { id: idle; interval: 90000; onTriggered: if (!busy) { open = false; pass.text = ""; stage.forceActiveFocus() } }
    function login() { if (busy || userName === "") return; busy = true; msg.text = ""; sddm.login(userName, pass.text, sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0) }
    Connections { target: sddm
        function onLoginFailed() { busy = false; pass.text = ""; msg.text = "Das stimmt nicht. Versuch es nochmal."; shake.start(); pass.forceActiveFocus() }
        function onLoginSucceeded() { fade.opacity = 1 } }
    Image { anchors.fill: parent; source: "wall.jpg"; fillMode: Image.PreserveAspectCrop }
    Image { id: own; anchors.fill: parent; source: "file:///var/lib/tigercore/lock/bild.jpg"; cache: false; visible: status === Image.Ready; fillMode: Image.PreserveAspectCrop }
    Image { anchors.fill: parent; source: own.status === Image.Ready ? "file:///var/lib/tigercore/lock/weich.jpg" : "bg.jpg"; fillMode: Image.PreserveAspectCrop; opacity: root.open ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } }
    Rectangle { anchors.fill: parent; color: "#000000"; opacity: root.open ? 0 : .42; Behavior on opacity { NumberAnimation { duration: 300 } } }
    Item { id: stage; anchors.fill: parent; focus: true; Keys.onPressed: (e) => { root.wake(); e.accepted = true }
        MouseArea { anchors.fill: parent; onClicked: root.wake() } }
    Column { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 56; spacing: 12; opacity: root.open ? 0 : 1; Behavior on opacity { NumberAnimation { duration: 250 } }
        Image { source: "mark.png"; width: 58; height: 58; anchors.horizontalCenter: parent.horizontalCenter; SequentialAnimation on opacity { loops: Animation.Infinite; NumberAnimation { to: .55; duration: 1300; easing.type: Easing.InOutSine } NumberAnimation { to: 1; duration: 1300; easing.type: Easing.InOutSine } } }
        Text { text: "Klicken oder Taste drücken"; color: "#ff9d45"; style: Text.Outline; styleColor: "#160b05"; font.weight: Font.DemiBold; font.pixelSize: 19; font.family: "Noto Sans"; anchors.horizontalCenter: parent.horizontalCenter } }
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: { var d = new Date(); clock.text = Qt.formatTime(d, "HH:mm"); date.text = ["Sonntag","Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag"][d.getDay()] + ", " + d.getDate() + ". " + ["Januar","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"][d.getMonth()] } }
    Column { anchors.horizontalCenter: parent.horizontalCenter; y: root.open ? parent.height * .07 : parent.height * .2; spacing: 2; Behavior on y { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
        Row { id: clock; property string text: "00:00"; anchors.horizontalCenter: parent.horizontalCenter
            property int size: root.open ? 84 : 138; Behavior on size { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            Repeater { model: 5; Text { text: clock.text.charAt(index); color: ["#ffc864", "#ffab45", "#fff0dc", "#ff8a26", "#ff6a12"][index]; style: Text.Outline; styleColor: "#160b05"; font.pixelSize: clock.size; font.weight: Font.Black; font.family: "Noto Sans" } } }
        Text { id: date; anchors.horizontalCenter: parent.horizontalCenter; color: "#ffb25e"; style: Text.Outline; styleColor: "#160b05"; font.weight: Font.DemiBold; font.pixelSize: 24; font.family: "Noto Sans" } }
    Rectangle { id: card; width: 380; height: 330; radius: 40; anchors.horizontalCenter: parent.horizontalCenter; anchors.horizontalCenterOffset: root.pad ? -134 : 0; Behavior on anchors.horizontalCenterOffset { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } y: root.open ? parent.height * .37 : parent.height * .55; opacity: root.open ? 1 : 0; visible: opacity > .01; Behavior on y { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } Behavior on opacity { NumberAnimation { duration: 300 } }
        color: "#a8140f0c"; border.color: "#70ffe2cc"
        transform: Translate { id: tr }
        SequentialAnimation { id: shake; NumberAnimation { target: tr; property: "x"; to: 12; duration: 50 } NumberAnimation { target: tr; property: "x"; to: -12; duration: 90 } NumberAnimation { target: tr; property: "x"; to: 0; duration: 60 } }
        Image { source: "mark.png"; width: 84; height: 84; anchors.horizontalCenter: parent.horizontalCenter; y: 24 }
        ListView { id: list; visible: userModel.count > 0; model: userModel; currentIndex: root.user; orientation: ListView.Horizontal; width: 300; height: 34; anchors.horizontalCenter: parent.horizontalCenter; y: 120; clip: true; snapMode: ListView.SnapOneItem; highlightRangeMode: ListView.StrictlyEnforceRange; highlightMoveDuration: 160
            delegate: Item { property string login: model.name; width: 300; height: 34; Text { anchors.centerIn: parent; text: model.realName !== "" ? model.realName : model.name; color: "#ffa143"; font.pixelSize: 23; font.weight: Font.Bold; font.family: "Noto Sans" } } }
        Text { visible: userModel.count > 1 && list.currentIndex > 0; text: "‹"; color: "#ff8a2e"; font.pixelSize: 34; x: 24; y: 112; MouseArea { anchors.fill: parent; anchors.margins: -10; onClicked: list.decrementCurrentIndex() } }
        Text { visible: list.currentIndex < userModel.count - 1; text: "›"; color: "#ff8a2e"; font.pixelSize: 34; anchors.right: parent.right; anchors.rightMargin: 24; y: 112; MouseArea { anchors.fill: parent; anchors.margins: -10; onClicked: list.incrementCurrentIndex() } }
        Rectangle { visible: userModel.count === 0; width: 300; height: 36; radius: 18; color: "#90000000"; border.color: "#40ffbe8c"; anchors.horizontalCenter: parent.horizontalCenter; y: 118; TextInput { id: field; anchors.fill: parent; anchors.leftMargin: 18; verticalAlignment: TextInput.AlignVCenter; color: "#fff4ea"; font.pixelSize: 16; KeyNavigation.tab: pass } Text { anchors.centerIn: parent; text: "Benutzername"; color: "#8d7b6f"; visible: field.text === "" } }
        Rectangle { id: box; width: 300; height: 48; radius: 24; color: "#a0000000"; border.color: pass.activeFocus ? "#ff7a18" : "#40ffbe8c"; border.width: pass.activeFocus ? 2 : 1; anchors.horizontalCenter: parent.horizontalCenter; y: 172
            TextInput { id: pass; anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 20; verticalAlignment: TextInput.AlignVCenter; echoMode: TextInput.Password; passwordCharacter: "●"; color: "#ff9a48"; font.pixelSize: 17; clip: true; onTextChanged: idle.restart(); enabled: !busy; onAccepted: root.login(); Keys.onEscapePressed: { root.open = false; stage.forceActiveFocus() } }
            Text { anchors.centerIn: parent; text: root.guest ? "Kein Passwort nötig" : "Passwort oder PIN"; color: "#8d7b6f"; font.pixelSize: 16; visible: pass.text === ""; font.family: "Noto Sans" } }
        Rectangle { width: 300; height: 48; radius: 24; anchors.horizontalCenter: parent.horizontalCenter; y: 232; color: ma.pressed ? "#db5d0c" : ma.containsMouse ? "#ffa04a" : "#ff7a18"; border.color: "#90200800"; border.width: 1; Text { anchors.centerIn: parent; text: busy ? "Moment …" : "Anmelden"; color: "#150b05"; font.pixelSize: 18; font.weight: Font.Bold; font.family: "Noto Sans" } MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: root.login() } }
        Text { id: msg; anchors.horizontalCenter: parent.horizontalCenter; y: 292; color: "#ff8a5c"; font.pixelSize: 14; font.family: "Noto Sans"; text: keyboard.capsLock ? "Die Feststelltaste ist an." : "" } }
    Rectangle { id: padcard; width: 250; height: 330; radius: 40; anchors.left: card.right; anchors.leftMargin: 18; y: card.y; opacity: root.pad ? card.opacity : 0; visible: opacity > .01; color: "#a8140f0c"; border.color: "#70ffe2cc"
        Grid { anchors.centerIn: parent; columns: 3; spacing: 10
            Repeater { model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "←", "0", "→"]
                Rectangle { width: 64; height: 64; radius: 32; property bool go: modelData === "→"; color: go ? (pm.pressed ? "#db5d0c" : "#ff7a18") : pm.pressed ? "#90ff7a18" : pm.containsMouse ? "#48ffc08a" : "#24ffe0c4"; border.color: go ? "#90200800" : "#38ffe2cc"; scale: pm.pressed ? .92 : 1; Behavior on scale { NumberAnimation { duration: 90 } }
                    Text { anchors.centerIn: parent; text: modelData; color: parent.go ? "#150b05" : "#fff2e6"; font.pixelSize: 25; font.weight: Font.DemiBold; font.family: "Noto Sans" }
                    MouseArea { id: pm; anchors.fill: parent; hoverEnabled: true; onClicked: { idle.restart(); pass.forceActiveFocus(); if (modelData === "→") root.login(); else if (modelData === "←") pass.text = pass.text.slice(0, -1); else if (!root.busy) pass.text += modelData } } } } } }
    Row { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 34; spacing: 16; visible: root.open
        Repeater { model: [["Neu starten", 0], ["Ausschalten", 1]]
            Rectangle { width: 150; height: 42; radius: 21; color: m2.containsMouse ? "#60ff7a18" : "#80140f0c"; border.color: "#40ffbe8c"; Text { anchors.centerIn: parent; text: modelData[0]; color: "#f3e9e1"; font.pixelSize: 15; font.family: "Noto Sans" } MouseArea { id: m2; anchors.fill: parent; hoverEnabled: true; onClicked: { fade.opacity = 1; off.what = modelData[1]; off.start() } } } } }
    Text { anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 16; text: "TigerCoreOS 27"; color: "#b06a30"; font.pixelSize: 13; font.family: "Noto Sans" }
    Rectangle { id: fade; anchors.fill: parent; color: "#0d0b0a"; opacity: 0; Behavior on opacity { NumberAnimation { duration: 300 } }
        Image { source: "start-mark.png"; x: parent.width / 2 - 100; y: parent.height / 2 - 190 } Image { source: "start-word.png"; x: parent.width / 2 - width / 2; y: parent.height / 2 + 30 } }
}
