const CACHE_NAME = "deniska-student-app-v5";
const CORE = ["./","./learning.html","./learning.css","./student-space.html","./student-games.html","./chat.html",
  "./ai-agents.html","./study-tools.html","./devices.html","./quiz-game.html","./manifest.json","./pwa.js","./assets/app-icon.svg"];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(
    keys.filter(key => key.startsWith("deniska-") && key !== CACHE_NAME).map(key => caches.delete(key))
  )).then(() => self.clients.claim()));
});
self.addEventListener("fetch", event => {
  const request = event.request, url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.includes("/api/") || url.pathname.includes("/admin") ||
      url.pathname.includes("/student/auth") || url.pathname.includes("/device/")) {
    event.respondWith(fetch(request)); return;
  }
  if (request.mode === "navigate") {
    event.respondWith(fetch(request).then(response => {
      if (response.ok) { const copy=response.clone(); caches.open(CACHE_NAME).then(cache=>cache.put(request,copy)); }
      return response;
    }).catch(() => caches.match(request).then(hit => hit || caches.match("./learning.html"))));
    return;
  }
  event.respondWith(caches.match(request).then(hit => hit || fetch(request).then(response => {
    if (response.ok) { const copy=response.clone(); caches.open(CACHE_NAME).then(cache=>cache.put(request,copy)); }
    return response;
  })));
});
self.addEventListener("notificationclick", event => {
  const targetUrl = (event.notification.data && event.notification.data.url) || "./student-space.html";
  event.notification.close();
  event.waitUntil(clients.matchAll({type:"window",includeUncontrolled:true}).then(windows => {
    for (const client of windows) if ("focus" in client) return client.focus();
    return clients.openWindow(targetUrl);
  }));
});
