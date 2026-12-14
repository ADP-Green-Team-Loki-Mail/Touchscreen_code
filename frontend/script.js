
let enteredPIN = "";
let latest = null;          
let wsConnected = false;
let lastScreenKey = null;   
async function post(url, body) {
    const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
    });
    let data = {};
    try { data = await res.json(); } catch (e) { /* no body */ }
    return { ok: res.ok, data };
}

function connectWebSocket() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws`);

    ws.onopen = () => { wsConnected = true; };
    ws.onmessage = (event) => {
        latest = JSON.parse(event.data);
        render();
    };
    ws.onclose = () => {
        wsConnected = false;
        render();
        setTimeout(connectWebSocket, 2000);   // keep trying to reconnect
    };
}

function escapeHTML(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function render() {
    renderBanner();
    renderLockers();
    renderMainScreen();
}

function renderBanner() {
    const online = wsConnected && latest && latest.connected;
    document.getElementById("connectionStatus").innerText =
        online ? "🟢 Connected" : "🔴 Connection lost";

    const battery = latest && latest.battery !== null ? `${latest.battery}%` : "--%";
    document.getElementById("batteryStatus").innerText = `🔋 Battery: ${battery}`;

    document.getElementById("testButtons").style.display =
        latest && latest.debug ? "flex" : "none";
}

function renderLockers() {
    if (!latest) return;
    const labels = { empty: "EMPTY", outgoing: "OUTGOING PARCEL", unknown: "UNKNOWN" };
    document.getElementById("lockerPanel").innerHTML = latest.lockers.map((l) => {
        const status = l.status === "full" ? `${escapeHTML(l.room)} FULL` : labels[l.status];
        return `<div class="locker">LOCKER ${l.id}<br><strong>${status}</strong></div>`;
    }).join("");
}

function renderMainScreen() {
    const online = wsConnected && latest && latest.connected;
    const s = latest || {};
    const key = JSON.stringify([online, s.mode, s.destination_room, s.pin_locked,
                                s.lift_help_received, s.deposit_recorded]);
    if (key === lastScreenKey) return;
    lastScreenKey = key;

    const screen = document.getElementById("mainScreen");

    if (!online) { screen.innerHTML = connectionScreen(); return; }

    switch (s.mode) {
        case "idle":            screen.innerHTML = idleScreen(); break;
        case "travelling":      screen.innerHTML = travellingScreen(s.destination_room); break;
        case "awaiting_pin":    s.pin_locked ? screen.innerHTML = lockoutScreen() : showPinScreen(); break;
        case "unlocked":        screen.innerHTML = unlockedScreen(); break;
        case "locker_closed":   screen.innerHTML = lockerClosedScreen(s.deposit_recorded); break;
        case "lift_assistance": screen.innerHTML = s.lift_help_received ? liftThanksScreen() : liftScreen(); break;
        case "low_battery":     screen.innerHTML = lowBatteryScreen(); break;
        case "unlock_pending":
    screen.innerHTML = `
        <h2>UNLOCKING LOCKER</h2>
        <p>Please wait...</p>`;
    break;

case "delivery_missed":
    screen.innerHTML = `
        <h2>DELIVERY MISSED</h2>
        <p>Please contact the post room.</p>`;
    break;
        default:                screen.innerHTML = idleScreen();
    }
}


function idleScreen() {
    return `<h2>LOKI IS READY</h2><p>Waiting for the next delivery.</p>`;
}

function travellingScreen(room) {
    const where = room ? `ROOM ${escapeHTML(room)}` : "MY DESTINATION";
    return `<h2>ON MY WAY TO ${where}</h2><p>Please keep corridors clear.</p>`;
}

function showPinScreen() {
    enteredPIN = "";
    document.getElementById("mainScreen").innerHTML = `
        <h2>PARCEL COLLECTION</h2>
        <p>Please enter your 4-digit PIN</p>
        <div class="pin-display" id="pinDisplay">----</div>
        <p class="pin-message" id="pinMessage"></p>
        <div class="keypad">
            ${["1","2","3","4","5","6","7","8","9","0"]
                .map((n) => `<button onclick="addNumber('${n}')">${n}</button>`).join("")}
            <button onclick="clearPIN()">CLEAR</button>
            <button onclick="checkPIN()">ENTER</button>
        </div>`;
}

function lockoutScreen() {
    return `
        <h2>TOO MANY INCORRECT ATTEMPTS</h2>
        <p>PIN entry temporarily disabled.</p>
        <p>Please contact post-room staff.</p>`;
}

function unlockedScreen() {
    return `
        <h2>PIN ACCEPTED</h2>
        <h2>PLEASE TAKE YOUR PARCEL</h2>
        <p>Your locker is now unlocked.</p>
        <label>
            <input type="checkbox" id="depositCheckbox" onchange="declareDeposit(this.checked)">
            I'm depositing a parcel back into the empty locker.
        </label>
        <p>Please close the locker door when finished.</p>`;
}

function lockerClosedScreen(depositRecorded) {
    const message = depositRecorded
        ? "Your outgoing parcel has been recorded."
        : "No outgoing parcel was declared.";
    return `
        <h2>LOCKER CLOSED</h2>
        <p>Thank you for collecting your parcel.</p>
        <p>${message}</p>
        <h2>LOKI IS READY TO CONTINUE</h2>`;
}

function liftScreen() {
    return `
        <h2>LIFT ASSISTANCE REQUIRED</h2>
        <p>LOKI needs help using the lift.</p>
        <h3>Please follow these steps:</h3>
        <p>1. Please call the lift.</p>
        <p>2. Please press the button for LOKI's destination floor.</p>
        <p>3. LOKI will wait until the lift arrives.</p>
        <button onclick="liftHelpProvided()">LIFT HELP PROVIDED</button>`;
}

function liftThanksScreen() {
    return `
        <h2>THANK YOU!</h2>
        <p>Lift assistance received.</p>
        <p>LOKI is preparing to enter the lift.</p>`;
}

function lowBatteryScreen() {
    return `
        <h2>⚠ LOW BATTERY</h2>
        <h3>LOKI is running low on power.</h3>
        <p>Returning to the post room to recharge.</p>
        <p>Please keep my path clear.</p>
        <h2>🔋 BATTERY LOW</h2>`;
}

function connectionScreen() {
    return `
        <h2>⚠ CONNECTION LOST</h2>
        <h3>LOKI has lost connection.</h3>
        <p>Please wait while connection is restored.</p>
        <p>LOKI will remain stationary if safe operation cannot be confirmed.</p>`;
}



function addNumber(number) {
    if (enteredPIN.length < 4) enteredPIN += number;
    updatePINDisplay();
}

function updatePINDisplay() {
    const display = document.getElementById("pinDisplay");
    if (display) display.innerText = enteredPIN.padEnd(4, "-");
}

function setPinMessage(text) {
    const el = document.getElementById("pinMessage");
    if (el) el.innerText = text;
}

function clearPIN() {
    enteredPIN = "";
    setPinMessage("");
    updatePINDisplay();
}

async function checkPIN() {
    if (enteredPIN.length !== 4) {
        setPinMessage("Please enter all 4 digits.");
        return;
    }
    try {
        const { ok, data } = await post("/api/pin", { pin: enteredPIN });
        if (!ok) {
            setPinMessage("Sorry, LOKI can't take a PIN right now.");
        } else if (!data.ok && !data.locked) {
            setPinMessage(`Incorrect PIN. ${data.attempts_left} attempt(s) left.`);
        }
        // On success or lockout the backend pushes a new state and the screen changes itself.
    } catch (e) {
        setPinMessage("Could not reach LOKI. Please try again.");
    }
    enteredPIN = "";
    updatePINDisplay();
}



function declareDeposit(declared) {
    if (!latest || latest.active_locker === null) return;
    post(`/api/locker/${latest.active_locker}/declare-deposit`, { declared });
}

function liftHelpProvided() {
    post("/api/lift-help");
}



function debugSet(body) { post("/api/debug/set", body); }
function debugCloseLocker() { post("/api/debug/close-locker"); }

render();
connectWebSocket();
