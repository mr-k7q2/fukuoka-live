// 画面の部品は手元に保存して素早く開く。公演データは毎回取りに行き、つながらないときだけ前回分を出す。
const CACHE = "fukuoka-live-v8";
const THUMBS = "fukuoka-live-thumbs";  // サムネイルは名前が中身で決まるので、一度取ったら保存分を使う
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./icons/icon-192.png?v=2"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE && k !== THUMBS).map((k) => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.includes("/thumbs/")) {
    e.respondWith(caches.open(THUMBS).then((c) => c.match(e.request).then((hit) => hit || fetch(e.request).then((res) => {
      if (res.ok) c.put(e.request, res.clone());
      return res;
    }))));
    return;
  }
  // データと画面本体は「新しいものを優先、だめなら保存分」
  e.respondWith(
    fetch(e.request).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); }
      return res;
    }).catch(() => caches.match(e.request).then((r) => r || caches.match("./index.html")))
  );
});
