#include "provisioning.h"
#include "server_root_ca.h"

#include <ArduinoJson.h>
#include <DNSServer.h>
#include <HTTPClient.h>
#include <NimBLEDevice.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <time.h>
#include <esp_wifi.h>

namespace DeniskaProvisioning {
namespace {
constexpr char SERVICE_UUID[] = "6d8f0001-6f2a-4d9b-a4c1-64656e69736b";
constexpr char CONFIG_UUID[]  = "6d8f0002-6f2a-4d9b-a4c1-64656e69736b";
constexpr uint32_t BLE_WINDOW_MS = 90000;
constexpr uint32_t WIFI_CONNECT_WINDOW_MS = 15000;
constexpr uint32_t RETRY_INTERVAL_MS = 10000;

Preferences prefs;
DNSServer dns;
WebServer portal(80);
String apiBase;
String ssid;
String password;
String pendingSsid;
String pendingPassword;
bool pendingNetworkTest = false;
bool candidateNetworkFailed = false;
String setupApPassword;
String device;
String token;
String pendingDevice;
String pendingCode;
bool portalStarted = false;
StatusExtras statusExtras = nullptr;
VoiceControl voiceControl = nullptr;
bool bleStarted = false;
bool wifiAttempting = false;
bool provisioned = false;
bool claimInProgress = false;
bool wifiConnectedLogged = false;
bool clockSyncStarted = false;
bool clockReady = false;
unsigned long lastClockSyncAt = 0;
unsigned long setupStartedAt = 0;
unsigned long wifiAttemptAt = 0;
unsigned long lastRetryAt = 0;
unsigned long lastClaimAttemptAt = 0;

String claimUrl() {
    String base = apiBase;
    while (base.endsWith("/")) base.remove(base.length() - 1);
    return base + "/api/v1/device/claim";
}

void saveClaimCredentials(const String& newDevice, const String& newCode) {
    if (newDevice.isEmpty() || newCode.length() < 32) return;
    prefs.begin("deniska", false);
    prefs.putString("pending_device", newDevice);
    prefs.putString("pending_code", newCode);
    prefs.end();
    pendingDevice = newDevice;
    pendingCode = newCode;
    Serial.println("Account authorization received over encrypted BLE.");
}

void saveNetwork(const String& newSsid, const String& newPassword,
                 const String& newDevice, const String& newCode) {
    if (newSsid.isEmpty() || newSsid.length() > 32 ||
        newPassword.length() > 63 ||
        (!newPassword.isEmpty() && newPassword.length() < 8)) {
        Serial.println("Wi-Fi configuration rejected: invalid SSID or password length.");
        return;
    }
    pendingSsid = newSsid;
    pendingPassword = newPassword;
    pendingNetworkTest = true;
    candidateNetworkFailed = false;
    if (!newDevice.isEmpty() && !newCode.isEmpty()) {
        saveClaimCredentials(newDevice, newCode);
    }
    // Never replace known-good NVS credentials until the new network is
    // actually reachable. Keep the setup AP available during this test.
    WiFi.disconnect(false, false);
    WiFi.mode(portalStarted ? WIFI_AP_STA : WIFI_STA);
    WiFi.begin(pendingSsid.c_str(), pendingPassword.c_str());
    wifiAttemptAt = millis();
    wifiAttempting = true;
    Serial.println("Testing new Wi-Fi credentials; existing saved credentials are preserved.");
}

bool exchangeClaim() {
    if (pendingDevice.isEmpty() || pendingCode.isEmpty()) return false;
    HTTPClient http;
    WiFiClientSecure client;
    client.setCACert(DENISKA_SERVER_ROOT_CA);
    if (!http.begin(client, claimUrl())) return false;
    http.setTimeout(10000);
    http.addHeader("Content-Type", "application/json");
    JsonDocument body;
    body["device_id"] = pendingDevice;
    body["pairing_code"] = pendingCode;
    body["firmware_version"] = "0.4.2";
    String request;
    serializeJson(body, request);
    int code = http.POST(request);
    String response = code > 0 ? http.getString() : "";
    http.end();
    if (code < 200 || code >= 300) {
        Serial.printf("Device claim failed: HTTP %d\n", code);
        return false;
    }
    JsonDocument result;
    if (deserializeJson(result, response) || !result["device_token"].is<const char*>()) {
        Serial.println("Device claim response was invalid.");
        return false;
    }
    token = result["device_token"].as<String>();
    device = pendingDevice;
    prefs.begin("deniska", false);
    prefs.putString("device_id", device);
    prefs.putString("device_token", token);
    prefs.remove("pending_device");
    prefs.remove("pending_code");
    prefs.end();
    pendingDevice = "";
    pendingCode = "";
    Serial.println("Device successfully claimed; token saved in NVS.");
    return true;
}

void stopProvisioningTransports() {
    if (bleStarted) {
        NimBLEDevice::deinit(true);
        bleStarted = false;
    }
    if (portalStarted) {
        portal.stop();
        dns.stop();
        WiFi.softAPdisconnect(true);
        portalStarted = false;
    }
}

void configurePortalRoutes() {
    portal.on("/", HTTP_GET, []() {
        const String page = R"HTML(
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#10243a">
<title>Deniska device</title>
<style>
:root{color-scheme:light}*{box-sizing:border-box}
body{font:16px system-ui,sans-serif;max-width:460px;margin:28px auto;padding:0 18px;color:#172536;background:#f5f8fa}
main{background:#fff;padding:22px;border-radius:16px;box-shadow:0 4px 20px #10243a12}
h1{font-size:25px;margin:0 0 8px}p{line-height:1.5;color:#526273}
label{display:block;font-weight:600;margin:18px 0 7px}
select,input{width:100%;padding:13px;border:1px solid #9aa8b7;border-radius:9px;font:inherit;background:#fff}
button{cursor:pointer;border:0;border-radius:9px;padding:12px 14px;font:inherit;font-weight:650}
.primary{width:100%;margin-top:22px;background:#087e69;color:#fff}
.secondary{background:#e9eff3;color:#172536}
.row{display:flex;gap:9px;align-items:center}.row select{flex:1;min-width:0}.row button{white-space:nowrap}
.password-wrap{display:flex;gap:8px}.password-wrap input{flex:1;min-width:0}.password-wrap button{background:#e9eff3}
.hint{font-size:13px;color:#596b7b;margin:9px 0}
#message{font-size:14px;min-height:22px;margin-top:14px}
body{max-width:760px}
header{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin-bottom:14px}
header h1{margin:0}#updated{font-size:13px;color:#596b7b}
#overview{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:18px}
.card{background:#fff;padding:16px;border-radius:14px;box-shadow:0 4px 20px #10243a12}
.card h2{font-size:15px;margin:0 0 10px;color:#10243a}
.kv{display:flex;justify-content:space-between;gap:10px;font-size:14px;padding:5px 0;border-top:1px solid #eef2f5}
.kv:first-of-type{border-top:0}.kv span:first-child{color:#596b7b}
.kv span:last-child{text-align:right;word-break:break-all;font-weight:600}
.ok{color:#087e69}.warn{color:#a86b00}.bad{color:#b42318}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:currentColor}
.talkbox{background:#fff;padding:16px;border-radius:14px;box-shadow:0 4px 20px #10243a12;margin-bottom:12px;text-align:center}
#talk{width:100%;padding:18px;font-size:19px;background:#087e69;color:#fff}
#talk.stop{background:#b42318}#talk:disabled{background:#9aa8b7;cursor:not-allowed}
#talkHint{font-size:13px;color:#596b7b;margin:9px 0 0}
#offline{display:none;background:#fdecea;color:#b42318;padding:10px 14px;border-radius:10px;margin-bottom:12px;font-size:14px}
</style>
</head>
<body>
<header><h1>Deniska device</h1><span id="updated">Loading status…</span></header>
<div id="offline" role="alert">Lost contact with the board. Reconnect to DENISKA-SETUP or your home Wi-Fi.</div>
<div class="talkbox">
<button id="talk" type="button" disabled>Start talking</button>
<p id="talkHint">Checking voice…</p>
</div>
<section id="overview" aria-live="polite"></section>
<main>
<h1>Wi-Fi setup</h1>
<p>Select your home Wi-Fi network. Deniska supports <b>2.4 GHz Wi-Fi only</b>.</p>
<form method="POST" action="/configure" id="wifiForm">
<label for="ssid">Available 2.4 GHz networks</label>
<div class="row">
<select id="ssid" name="ssid" required>
<option value="">Scanning for networks…</option>
</select>
<button class="secondary" type="button" id="refresh">Refresh</button>
</div>
<p class="hint">5 GHz-only networks cannot be used. If your router has separate names, choose its 2.4 GHz network.</p>
<label for="password">Wi-Fi password</label>
<div class="password-wrap">
<input id="password" name="password" type="password" maxlength="63" autocomplete="current-password" placeholder="Enter Wi-Fi password">
<button type="button" id="togglePassword" aria-label="Show password" aria-pressed="false">Show</button>
</div>
<p class="hint" id="securityHint">Choose a network to check whether it needs a password.</p>
<button class="primary" type="submit" id="connect">Connect Deniska</button>
</form>
<div id="message" role="status" aria-live="polite"></div>
</main>
<script>
const select=document.getElementById('ssid');
const password=document.getElementById('password');
const hint=document.getElementById('securityHint');
const message=document.getElementById('message');
const connect=document.getElementById('connect');
let networks=[];
function updatePasswordRule(){
 const selected=networks.find(n=>n.ssid===select.value);
 const needsPassword=selected?!selected.open:true;
 password.required=needsPassword;
 password.disabled=!!selected&&selected.open;
 if(selected&&selected.open){password.value='';hint.textContent='This is an open network; no password is required.';}
 else if(selected){hint.textContent='This secured network requires its Wi-Fi password.';}
 else{hint.textContent='Choose a network to check whether it needs a password.';}
}
async function scan(){
 const previous=select.value;
 select.replaceChildren(new Option('Scanning for 2.4 GHz networks…',''));
 message.textContent='Scanning nearby Wi-Fi networks…';
 document.getElementById('refresh').disabled=true;
 try{
  const response=await fetch('/networks',{cache:'no-store'});
  if(!response.ok)throw new Error('Scan request failed');
  networks=await response.json();
  select.replaceChildren(new Option('Choose a Wi-Fi network…',''));
  networks.forEach(n=>{
   const security=n.open?'Open':'Password required';
   const label=n.ssid+' · '+n.rssi+' dBm · '+security;
   select.add(new Option(label,n.ssid));
  });
  if(previous&&networks.some(n=>n.ssid===previous))select.value=previous;
  if(!networks.length){
   select.add(new Option('No 2.4 GHz networks found',''));
   message.textContent='No networks found. Move closer to your router and refresh.';
  }else{message.textContent=networks.length+' nearby 2.4 GHz network(s) found.';}
  updatePasswordRule();
 }catch(e){select.replaceChildren(new Option('Could not scan. Tap Refresh.',''));message.textContent='Wi-Fi scan failed. Please refresh and try again.';}
 finally{document.getElementById('refresh').disabled=false;}
}
select.addEventListener('change',updatePasswordRule);
document.getElementById('refresh').addEventListener('click',scan);
document.getElementById('togglePassword').addEventListener('click',()=>{
 const show=password.type==='password';
 password.type=show?'text':'password';
 const button=document.getElementById('togglePassword');
 button.textContent=show?'Hide':'Show';
 button.setAttribute('aria-label',show?'Hide password':'Show password');
 button.setAttribute('aria-pressed',String(show));
});
document.getElementById('wifiForm').addEventListener('submit',e=>{
 if(!select.value){e.preventDefault();message.textContent='Please select a Wi-Fi network.';return;}
 connect.disabled=true;connect.textContent='Connecting…';message.textContent='Sending Wi-Fi details to Deniska…';
});
scan();
const overview=document.getElementById('overview');
function uptime(s){const d=Math.floor(s/86400),h=Math.floor(s%86400/3600),m=Math.floor(s%3600/60);return(d?d+'d ':'')+(h?h+'h ':'')+m+'m '+(s%60)+'s';}
function signal(r){return r>=-60?['Strong','ok']:r>=-72?['Fair','warn']:['Weak','bad'];}
function yes(v,good,bad){return v?[good||'Yes','ok']:[bad||'No','bad'];}
function card(title,rows){
 const c=document.createElement('div');c.className='card';
 const h=document.createElement('h2');h.textContent=title;c.append(h);
 rows.forEach(([k,v,cls])=>{
  const r=document.createElement('div');r.className='kv';
  const a=document.createElement('span');a.textContent=k;
  const b=document.createElement('span');
  if(cls){b.className=cls;const d=document.createElement('i');d.className='dot';b.append(d);}
  b.append(document.createTextNode(v===undefined||v===null||v===''?'—':String(v)));
  r.append(a,b);c.append(r);
 });
 return c;
}
const talk=document.getElementById('talk'),talkHint=document.getElementById('talkHint');
let talkActive=false,talkBusy=false;
function renderTalk(v){
 if(talkBusy)return;
 talkActive=!!v.button_session;
 talk.classList.toggle('stop',talkActive);
 if(v.mode==='unavailable'){
  talk.disabled=true;talk.textContent='Start talking';
  talkHint.textContent='Voice unavailable: the board needs Wi-Fi and either pairing or a shared key.';
 }else if(v.web_session){
  talk.disabled=true;talk.textContent='Session started from website';
  talkHint.textContent='Stop it from the website, or wait for it to end.';
 }else{
  talk.disabled=false;talk.textContent=talkActive?'Stop talking':'Start talking';
  talkHint.textContent=talkActive?'Listening. Ask your question. Up to 6 questions or 2 minutes.':'Tap, then ask your question out loud. The BOOT button does the same.';
 }
}
talk.addEventListener('click',async()=>{
 talkBusy=true;talk.disabled=true;
 const want=talkActive?'stop':'start';
 talk.textContent=want==='start'?'Starting…':'Stopping…';
 try{
  const r=await fetch('/voice',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'action='+want});
  const d=await r.json();
  if(want==='start'&&!d.active)talkHint.textContent='Could not start voice. Check Wi-Fi and the Voice card below.';
 }catch(e){talkHint.textContent='Could not reach the board.';}
 talkBusy=false;refreshStatus();
});
function render(s){
 renderTalk(s.voice||{});
 const w=s.wifi||{},p=s.pairing||{},v=s.voice||{},c=s.camera||{},hb=s.heartbeat||{},ap=s.setup_ap||{};
 const sig=w.connected?signal(w.rssi):null;
 const mode={paired:['Paired to an account','ok'],shared_key:['Account-free (shared key)','ok'],unavailable:['Unavailable','bad']}[v.mode]||['Unknown','warn'];
 const session=v.button_session?'Running (button)':v.web_session?'Running (website)':'Idle';
 const hbText=hb.last_http?('HTTP '+hb.last_http+(hb.seconds_ago!==undefined?' · '+hb.seconds_ago+' s ago':'')):'Not sent yet';
 const hbCls=hb.last_http===200?'ok':hb.last_http?'bad':'warn';
 const reset=s.reset_reason||'';
 const resetCls=/brownout|crash|watchdog/.test(reset)?'bad':'';
 let host=s.backend||'';try{host=new URL(s.backend).host;}catch(e){}
 overview.replaceChildren(
  card('Wi-Fi',[
   ['Status',...yes(w.connected,'Connected','Not connected')],
   ['Network',w.connected?s.ssid:(w.saved_network||'None saved')],
   ['IP address',s.ip],
   ['Signal',sig?w.rssi+' dBm · '+sig[0]:'',sig?sig[1]:''],
   ['Channel',w.channel],['Gateway',w.gateway],['MAC',w.mac]]),
  card('Account & pairing',[
   ['Paired',p.paired?'Yes':'Not paired',p.paired?'ok':'warn'],
   ['Device ID',p.device_id?p.device_id.slice(0,8)+'…':''],
   ['Pairing in progress',p.claim_pending?'Yes':'No'],
   ['Bluetooth pairing',p.ble_advertising?'On (Deniska-S3-SETUP)':'Off']]),
  card('Voice',[
   ['Mode',...mode],['Session',session,v.button_session||v.web_session?'ok':''],
   ['Stream',v.stream],['Microphone',v.microphone],['Speaker',v.speaker]]),
  card('Server',[
   ['Backend',host],
   ['Clock synced',...yes(s.clock_synced,'Yes (HTTPS ready)','Not yet')],
   ['Last heartbeat',hbText,hbCls]]),
  card('Camera',[
   ['Status',(c.status||'').replace(/_/g,' ')],['Camera IP',c.ip],
   ['Camera Wi-Fi',...yes(c.wifi,'Connected','Not connected')],
   ['Streaming',c.server_connected?'Yes':'No']]),
  card('Board',[
   ['Firmware',s.firmware],['Chip',s.chip],['Uptime',s.uptime_s!==undefined?uptime(s.uptime_s):''],
   ['Free memory',s.free_heap?Math.round(s.free_heap/1024)+' KB':''],
   ['Free PSRAM',s.free_psram?Math.round(s.free_psram/1024)+' KB':''],
   ['Last restart',reset,resetCls],
   ['Setup hotspot',ap.active?(ap.ssid+' · '+ap.clients+' connected'):'Off']])
 );
}
async function refreshStatus(){
 try{
  const r=await fetch('/status',{cache:'no-store'});
  if(!r.ok)throw new Error();
  render(await r.json());
  document.getElementById('offline').style.display='none';
  document.getElementById('updated').textContent='Updated '+new Date().toLocaleTimeString();
 }catch(e){document.getElementById('offline').style.display='block';}
}
refreshStatus();setInterval(refreshStatus,3000);
</script>
</body></html>
)HTML";
        portal.sendHeader("Cache-Control", "no-store");
        portal.send(200, "text/html; charset=utf-8", page);
    });

    portal.on("/networks", HTTP_GET, []() {
        Serial.printf("[WiFiScan] start mode=%d status=%d\n", (int)WiFi.getMode(), (int)WiFi.status());
        const int count = WiFi.scanNetworks(false, true);
        Serial.printf("[WiFiScan] raw_count=%d mode=%d status=%d\n", count, (int)WiFi.getMode(), (int)WiFi.status());
        if (count > 0) {
            for (int i = 0; i < count; ++i) {
                Serial.printf("[WiFiScan] SSID=\"%s\" CH=%u RSSI=%d AUTH=%d\n",
                              WiFi.SSID(i).c_str(), (unsigned)WiFi.channel(i),
                              WiFi.RSSI(i), (int)WiFi.encryptionType(i));
            }
        }
        JsonDocument result;
        JsonArray networks = result.to<JsonArray>();
        if (count >= 0) {
            for (int i = 0; i < count; ++i) {
                // ESP32-S3 is a 2.4 GHz-only radio. Keep the channel
                // check explicit so the setup list never offers other bands.
                const uint8_t channel = WiFi.channel(i);
                if (channel < 1 || channel > 13) continue;
                const String foundSsid = WiFi.SSID(i);
                if (foundSsid.isEmpty()) continue;
                bool duplicate = false;
                for (JsonObject existing : networks) {
                    if (existing["ssid"].as<String>() == foundSsid) {
                        duplicate = true;
                        if (WiFi.RSSI(i) > (existing["rssi"] | -127)) {
                            existing["rssi"] = WiFi.RSSI(i);
                            existing["open"] = WiFi.encryptionType(i) == WIFI_AUTH_OPEN;
                        }
                        break;
                    }
                }
                if (duplicate) continue;
                JsonObject network = networks.add<JsonObject>();
                network["ssid"] = foundSsid;
                network["rssi"] = WiFi.RSSI(i);
                network["open"] = WiFi.encryptionType(i) == WIFI_AUTH_OPEN;
            }
        }
        WiFi.scanDelete();
        String response;
        serializeJson(result, response);
        portal.sendHeader("Cache-Control", "no-store");
        portal.send(200, "application/json", response);
    });

    portal.on("/status", HTTP_GET, []() {
        JsonDocument status;
        if (WiFi.status() == WL_CONNECTED) {
            status["state"] = "connected";
            status["ssid"] = WiFi.SSID();
            status["ip"] = WiFi.localIP().toString();
        } else if (pendingNetworkTest && wifiAttempting) {
            status["state"] = "connecting";
        } else if (candidateNetworkFailed) {
            status["state"] = "failed";
        } else {
            status["state"] = "waiting";
        }
        const bool connected = WiFi.status() == WL_CONNECTED;
        JsonObject wifi = status["wifi"].to<JsonObject>();
        wifi["connected"] = connected;
        wifi["saved_network"] = ssid;
        if (connected) {
            wifi["rssi"] = WiFi.RSSI();
            wifi["channel"] = WiFi.channel();
            wifi["gateway"] = WiFi.gatewayIP().toString();
        }
        wifi["mac"] = WiFi.macAddress();
        JsonObject ap = status["setup_ap"].to<JsonObject>();
        ap["active"] = portalStarted;
        ap["ssid"] = "DENISKA-SETUP";
        ap["ip"] = WiFi.softAPIP().toString();
        ap["clients"] = WiFi.softAPgetStationNum();
        status["clock_synced"] = clockReady;
        if (clockReady) status["time_epoch"] = (long)time(nullptr);
        JsonObject pairing = status["pairing"].to<JsonObject>();
        pairing["paired"] = !token.isEmpty();
        pairing["device_id"] = device;
        pairing["claim_pending"] = !pendingDevice.isEmpty();
        pairing["ble_advertising"] = bleStarted;
        status["backend"] = apiBase;
        if (statusExtras) statusExtras(status.as<JsonObject>());
        String response;
        serializeJson(status, response);
        portal.sendHeader("Cache-Control", "no-store");
        portal.send(200, "application/json", response);
    });

    // Start/Stop talking from the status page. POST only, so a link or a page
    // preload cannot start a session (and spend voice quota) by accident.
    portal.on("/voice", HTTP_POST, []() {
        if (!voiceControl) {
            portal.send(503, "application/json", "{\"error\":\"voice control unavailable\"}");
            return;
        }
        const String action = portal.arg("action");
        if (action != "start" && action != "stop") {
            portal.send(400, "application/json", "{\"error\":\"action must be start or stop\"}");
            return;
        }
        const bool active = voiceControl(action == "start");
        portal.sendHeader("Cache-Control", "no-store");
        portal.send(200, "application/json", active ? "{\"active\":true}" : "{\"active\":false}");
    });

    portal.on("/configure", HTTP_POST, []() {
        String newSsid = portal.arg("ssid");
        String newPassword = portal.arg("password");
        if (newSsid.isEmpty()) {
            portal.send(400, "text/plain", "Please select a Wi-Fi network.");
            return;
        }

        bool networkFound = false;
        bool passwordRequired = true;
        const int count = WiFi.scanNetworks(false, true);
        if (count >= 0) {
            for (int i = 0; i < count; ++i) {
                const uint8_t channel = WiFi.channel(i);
                if (channel < 1 || channel > 13) continue;
                if (WiFi.SSID(i) == newSsid) {
                    networkFound = true;
                    passwordRequired = WiFi.encryptionType(i) != WIFI_AUTH_OPEN;
                    break;
                }
            }
        }
        WiFi.scanDelete();
        if (!networkFound) {
            portal.send(400, "text/plain",
                "That Wi-Fi network is no longer visible. Return to the setup page and refresh the network list.");
            return;
        }
        if (passwordRequired && newPassword.isEmpty()) {
            portal.send(400, "text/plain", "Please enter the password for this secured Wi-Fi network.");
            return;
        }

        portal.send(200, "text/html; charset=utf-8",
            "<!doctype html><html><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Deniska Wi-Fi</title><body style='font:17px system-ui;max-width:440px;margin:32px auto;padding:0 18px'>"
            "<h2 id='title'>Connecting Deniska to Wi-Fi…</h2><p id='message'>Please keep this page open.</p>"
            "<p id='details'></p><script>"
            "async function check(){try{const r=await fetch('/status',{cache:'no-store'});const s=await r.json();"
            "if(s.state==='connected'){document.getElementById('title').textContent='Deniska is connected!';"
            "document.getElementById('message').textContent='Wi-Fi connection successful. You can close this page.';"
            "document.getElementById('details').textContent='Network: '+s.ssid+' · Device IP: '+s.ip;return;}"
            "if(s.state==='failed'){document.getElementById('title').textContent='Could not connect';"
            "document.getElementById('message').textContent='Check the Wi-Fi password and try again. Your previous saved network, if any, has been kept.';return;}"
            "document.getElementById('message').textContent='Connecting… please wait.';"
            "}catch(e){document.getElementById('message').textContent='Checking connection…';}"
            "setTimeout(check,1500);}check();</script></body></html>");
        saveNetwork(newSsid, newPassword, "", "");
    });

    // Captive-portal probes used by Android, iOS, Windows and macOS.
    // Use HTTP_ANY because some operating systems probe with HEAD as well as GET.
    // A local HTTP redirect prompts supported phones to show their sign-in page.
    auto redirectToSetup = []() {
        portal.sendHeader("Cache-Control", "no-store");
        portal.sendHeader("Location", String("http://") + WiFi.softAPIP().toString() + "/", true);
        portal.send(302, "text/plain", "Open the Deniska Wi-Fi setup page.");
    };
    portal.on("/generate_204", HTTP_ANY, redirectToSetup);          // Android
    portal.on("/gen_204", HTTP_ANY, redirectToSetup);               // Android variants
    portal.on("/hotspot-detect.html", HTTP_ANY, redirectToSetup);   // Apple
    portal.on("/library/test/success.html", HTTP_ANY, redirectToSetup);
    portal.on("/connecttest.txt", HTTP_ANY, redirectToSetup);        // Windows
    portal.on("/ncsi.txt", HTTP_ANY, redirectToSetup);               // Windows
    portal.on("/success.txt", HTTP_ANY, redirectToSetup);
    portal.on("/canonical.html", HTTP_ANY, redirectToSetup);        // Apple variants
    portal.on("/success.html", HTTP_ANY, redirectToSetup);
    portal.on("/redirect", HTTP_ANY, redirectToSetup);

    // Root HEAD probes should resolve too; normal browser GET serves the page.
    portal.on("/", HTTP_HEAD, []() {
        portal.sendHeader("Cache-Control", "no-store");
        portal.send(200, "text/plain", "");
    });
    portal.onNotFound(redirectToSetup);
}

void startBle();

void startPortal() {
    if (portalStarted) return;
    stopProvisioningTransports();
    WiFi.mode(WIFI_AP_STA);
    // Set the regulatory domain to Nepal: 2.4 GHz channels 1-13.
    // This avoids silently missing channels outside a default region.
    wifi_country_t country = {};
    memcpy(country.cc, "NP", 2);
    country.schan = 1;
    country.nchan = 13;
    country.max_tx_power = 20;
    country.policy = WIFI_COUNTRY_POLICY_MANUAL;
    const esp_err_t countryResult = esp_wifi_set_country(&country);
    Serial.printf("[WiFiScan] country=NP result=%d\n", (int)countryResult);
    WiFi.setSleep(false);
    // Stable setup credential lets the owner join directly from the phone's
    // Wi-Fi Settings without needing USB serial or the Deniska web app.
    // Change this only together with the printed/on-device setup instructions.
    setupApPassword = "DeniskaSetup";
    // WPA2 protects the local HTTP provisioning session over the air.
    const bool apStarted = WiFi.softAP("DENISKA-SETUP", setupApPassword.c_str(), 6, false, 4);
    if (!apStarted) {
        Serial.println("ERROR: Failed to start DENISKA-SETUP Wi-Fi access point.");
        startBle();
        return;
    }
    dns.start(53, "*", WiFi.softAPIP());
    configurePortalRoutes();
    portal.begin();
    portalStarted = true;
    Serial.printf("Wi-Fi setup AP started: DENISKA-SETUP (WPA2, 2.4 GHz), IP http://%s\n",
                  WiFi.softAPIP().toString().c_str());
    Serial.printf("Phone setup: join DENISKA-SETUP with password %s, then open http://192.168.4.1.\n",
                  setupApPassword.c_str());
}

class ConfigCallbacks : public NimBLECharacteristicCallbacks {
    void onWrite(NimBLECharacteristic* characteristic, NimBLEConnInfo&) override {
        JsonDocument doc;
        const std::string value = characteristic->getValue();
        if (deserializeJson(doc, value)) return;
        String newSsid = doc["ssid"] | "";
        String newPassword = doc["password"] | "";
        String newDevice = doc["device_id"] | "";
        String newCode = doc["pairing_code"] | "";
        if (!newSsid.isEmpty()) {
            saveNetwork(newSsid, newPassword, newDevice, newCode);
        } else if (!newDevice.isEmpty() && newCode.length() >= 32 && token.isEmpty()) {
            saveClaimCredentials(newDevice, newCode);
        }
    }
};

void startBle() {
    if (bleStarted) return;
    // Do not switch away from AP+STA while the setup page is available.
    if (!portalStarted) WiFi.mode(WIFI_STA);
    // Bonding + LE Secure Connections encrypt the provisioning link. MITM is
    // not enabled because this board has no verified passkey display/input yet.
    NimBLEDevice::setSecurityAuth(true, false, true);
    NimBLEDevice::init("Deniska-S3-SETUP");
    static ConfigCallbacks configCallbacks;
    NimBLEServer* server = NimBLEDevice::createServer();
    NimBLEService* service = server->createService(SERVICE_UUID);
    NimBLECharacteristic* config = service->createCharacteristic(
        CONFIG_UUID, NIMBLE_PROPERTY::WRITE_ENC);
    config->setCallbacks(&configCallbacks);
    server->start();
    NimBLEAdvertising* advertising = NimBLEDevice::getAdvertising();
    advertising->addServiceUUID(SERVICE_UUID);
    // NimBLE 2.x does not advertise the device name by default, and the web page
    // finds the board by name. Flags + 128-bit UUID fill the 31-byte packet,
    // so the name goes in the scan response.
    advertising->enableScanResponse(true);
    advertising->setName("Deniska-S3-SETUP");
    advertising->start();
    bleStarted = true;
    setupStartedAt = millis();
    Serial.println("Encrypted BLE provisioning active: Deniska-S3-SETUP.");
}

void loadStored() {
    prefs.begin("deniska", true);
    ssid = prefs.getString("ssid", "");
    password = prefs.getString("password", "");
    device = prefs.getString("device_id", "");
    token = prefs.getString("device_token", "");
    pendingDevice = prefs.getString("pending_device", "");
    pendingCode = prefs.getString("pending_code", "");
    prefs.end();
}

} // namespace

void begin(const char* apiBaseUrl) {
    apiBase = apiBaseUrl ? apiBaseUrl : "";
    loadStored();
    setupStartedAt = millis();
    WiFi.setAutoReconnect(true);
    WiFi.setSleep(true);

    // Keep the phone setup network available even when a router is already
    // saved/connected. Wi-Fi provisioning is independent of the Deniska web app.
    startPortal();
    if (!ssid.isEmpty()) {
        WiFi.begin(ssid.c_str(), password.c_str());
        wifiAttemptAt = millis();
        wifiAttempting = true;
        Serial.println("Trying saved Wi-Fi credentials while DENISKA-SETUP remains available.");
    } else {
        Serial.println("No saved Wi-Fi credentials. Join DENISKA-SETUP and open http://192.168.4.1.");
    }
}

void update() {
    if (portalStarted) {
        dns.processNextRequest();
        portal.handleClient();
    }

    if (WiFi.status() == WL_CONNECTED) {
        if (pendingNetworkTest) {
            prefs.begin("deniska", false);
            prefs.putString("ssid", pendingSsid);
            prefs.putString("password", pendingPassword);
            prefs.end();
            ssid = pendingSsid;
            password = pendingPassword;
            pendingSsid = "";
            pendingPassword = "";
            pendingNetworkTest = false;
            candidateNetworkFailed = false;
            Serial.println("New Wi-Fi connection verified; credentials saved to NVS.");
        }
        if (!wifiConnectedLogged) {
            Serial.printf("Wi-Fi connected: SSID=%s, IP=%s, RSSI=%d dBm\n",
                          WiFi.SSID().c_str(), WiFi.localIP().toString().c_str(), WiFi.RSSI());
            wifiConnectedLogged = true;
        }
        wifiAttempting = false;
        WiFi.setSleep(true);

        // TLS certificate validation requires a trustworthy system clock.
        if (!clockSyncStarted || (!clockReady && millis() - lastClockSyncAt >= 30000)) {
            configTime(0, 0, "pool.ntp.org", "time.cloudflare.com");
            clockSyncStarted = true;
            lastClockSyncAt = millis();
            Serial.println("Synchronizing system time for verified HTTPS.");
        }
        if (!clockReady && time(nullptr) > 1700000000) {
            clockReady = true;
            Serial.println("System time synchronized; verified HTTPS is ready.");
        }

        // Keep the WPA2-protected local setup AP available alongside the
        // router connection so the owner can change Wi-Fi from phone Settings.
        if (token.isEmpty() && !bleStarted) startBle();
        if (!clockReady) return;

        if (!token.isEmpty()) {
            if (bleStarted) {
                NimBLEDevice::deinit(true);
                bleStarted = false;
            }
            // Leave DENISKA-SETUP running for local Wi-Fi maintenance.
            WiFi.mode(portalStarted ? WIFI_AP_STA : WIFI_STA);
            provisioned = true;
            return;
        }

        if (!pendingDevice.isEmpty() && !claimInProgress &&
            (lastClaimAttemptAt == 0 || millis() - lastClaimAttemptAt >= RETRY_INTERVAL_MS)) {
            lastClaimAttemptAt = millis();
            claimInProgress = true;
            const bool claimed = exchangeClaim();
            claimInProgress = false;
            if (!claimed) lastRetryAt = millis();
        }

        // Keep encrypted BLE available only while the owner still needs to
        // claim this board. It is stopped immediately after a token is saved.
        if (token.isEmpty() && !bleStarted) startBle();
        return;
    }

    wifiConnectedLogged = false;

    // A failed connection must never disable the retry loop. BLE recovery and
    // Wi-Fi reconnect attempts run independently.
    if (wifiAttempting && millis() - wifiAttemptAt >= WIFI_CONNECT_WINDOW_MS) {
        wifiAttempting = false;
        WiFi.disconnect(false, false);
        lastRetryAt = millis();
        if (pendingNetworkTest) {
            // Reject the candidate credentials without overwriting the last
            // working configuration. Resume the previous network if present.
            pendingSsid = "";
            pendingPassword = "";
            pendingNetworkTest = false;
            candidateNetworkFailed = true;
            Serial.println("New Wi-Fi credentials failed; previous saved credentials were kept.");
            if (!ssid.isEmpty()) {
                WiFi.mode(portalStarted ? WIFI_AP_STA : WIFI_STA);
                WiFi.begin(ssid.c_str(), password.c_str());
                wifiAttemptAt = millis();
                wifiAttempting = true;
            } else if (!portalStarted) {
                startPortal();
            }
        } else if (!portalStarted) {
            // Saved credentials failed: expose setup so the user can correct them.
            startPortal();
        }
    }

    if (!ssid.isEmpty() && !wifiAttempting &&
        (lastRetryAt == 0 || millis() - lastRetryAt >= RETRY_INTERVAL_MS)) {
        lastRetryAt = millis();
        WiFi.mode(portalStarted ? WIFI_AP_STA : WIFI_STA);
        WiFi.begin(ssid.c_str(), password.c_str());
        wifiAttemptAt = millis();
        wifiAttempting = true;
    }

    if (ssid.isEmpty() && bleStarted && millis() - setupStartedAt >= BLE_WINDOW_MS) {
        startPortal();
    }
}

bool ready() { return WiFi.status() == WL_CONNECTED && clockReady && !token.isEmpty(); }
void setStatusExtras(StatusExtras fill) { statusExtras = fill; }
void setVoiceControl(VoiceControl control) { voiceControl = control; }
bool online() { return WiFi.status() == WL_CONNECTED && clockReady; }
const String& wifiSsid() { return ssid; }
const String& wifiPassword() { return password; }
const String& deviceId() { return device; }
const String& deviceToken() { return token; }
} // namespace DeniskaProvisioning
