// Paunchpad Recorder: records its track's audio to a file, independently of
// Live's Record buttons. The audio goes through [sfrecord~ 2] in the device;
// this script decides when (REC / STOP, and Live's Play / Stop with AUTO on),
// names the files and shows what's happening. Every step is printed to the
// Max console (Window > Max Console), prefixed "Paunchpad Recorder:".
//
// Inlet: "bang" (the device loaded), "rec 0/1" (the REC button), "auto 0/1" (AUTO).
// Outlets: 0 -> sfrecord~ ("open <file>", 1, 0), 1 -> the status line,
//          2 -> the elapsed-time line, 3 -> the REC button (its display).

autowatch = 1;
inlets = 1;
outlets = 4;

var FOLDER = "Macintosh HD:/Users/arias/Music/Paunchpad Recordings";

var autoOn = 1;            // on by default: Live's Play starts recording, Stop stops it
var recording = false;
var startedAt = 0;
var file = "";
var playing = null;        // Live's transport, as last seen (null: not known yet)
var watcher = null;
var clock = new Task(showElapsed, this);
clock.interval = 1000;

function log(text) {
    post("Paunchpad Recorder: " + text + "\n");
}

function two(n) {
    return (n < 10 ? "0" : "") + n;
}

function stamp() {
    var d = new Date();
    return d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate()) + " "
        + two(d.getHours()) + "h" + two(d.getMinutes()) + "m" + two(d.getSeconds()) + "s";
}

function status(text) {
    outlet(1, "set", text);
}

// The device has loaded: 24-bit files, and watch Live's transport.
function bang() {
    outlet(0, "samptype", "int24");
    watcher = new LiveAPI(onTransport, "live_set");
    watcher.property = "is_playing";
    status(autoOn ? "AUTO: records when Live plays. Or press REC." : "Press REC to record.");
    log("ready (AUTO " + (autoOn ? "on" : "off") + "), files go to " + FOLDER);
}

function onTransport(args) {
    if (args[0] != "is_playing") {
        return;
    }
    var now = args[1] == 1;
    var first = playing === null;
    playing = now;
    if (first) {
        return;                 // the value when the device loads: not a change
    }
    log("Live " + (now ? "plays" : "stops"));
    if (!autoOn) {
        return;
    }
    if (now && !recording) {
        start();
    } else if (!now && recording) {
        stop();
    }
}

function rec(on) {
    log("REC " + (on ? "on" : "off"));
    if (on && !recording) {
        start();
    } else if (!on && recording) {
        stop();
    }
}

function auto(on) {
    autoOn = on ? 1 : 0;
    log("AUTO " + (autoOn ? "on" : "off"));
    if (!recording) {
        status(autoOn ? "AUTO: records when Live plays. Or press REC." : "Press REC to record.");
    }
}

function msg_int(v) {
    log("unexpected number " + v + " (send 'rec 1' or 'auto 1')");
}

function anything() {
    log("unknown message " + messagename);
}

function start() {
    file = FOLDER + "/Paunchpad set " + stamp() + ".aif";
    log("opening " + file);
    outlet(0, "open", file);
    outlet(0, 1);
    recording = true;
    startedAt = new Date().getTime();
    outlet(3, "set", 1);
    status("Recording: " + file.split("/").pop());
    showElapsed();
    clock.repeat();
    log("recording");
}

function stop() {
    outlet(0, 0);
    recording = false;
    clock.cancel();
    showElapsed();
    outlet(3, "set", 0);
    status("Stopped. Saved: " + file.split("/").pop());
    log("stopped, saved " + file);
}

function showElapsed() {
    var seconds = Math.floor((new Date().getTime() - startedAt) / 1000);
    var text = two(Math.floor(seconds / 3600)) + ":" + two(Math.floor(seconds / 60) % 60) + ":" + two(seconds % 60);
    outlet(2, "set", (recording ? "Recording for " : "Recorded ") + text);
}
