/* 卫戍协议 · ban位流派推荐 — PWA Service Worker
 * 1) 缓存核心页面/清单/图标：在线优先、离线回退缓存；
 * 2) 拦截系统分享（POST share-target）：把分享来的截图暂存到 Cache Storage，
 *    再 303 跳转到 ./index.html?shared=1，由页面读取并自动识别。
 */
const CACHE = 'ban-advisor-v1';
const SHARED_CACHE = 'ban-shared-v1';
const SCOPE = self.registration.scope;
const abs = (p) => new URL(p, SCOPE).href;
const CORE = ['./', './index.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './icons/icon-maskable-512.png'];
const SHARE_ACTION = abs('./share-target');
const SHARED_KEY = abs('./__shared_image__');

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(CORE)).catch(() => {}).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((k) => k !== CACHE && k !== SHARED_CACHE).map((k) => caches.delete(k))
    )).then(() => self.clients.claim())
  );
});

async function handleShare(request) {
  try {
    const form = await request.formData();
    let file = form.get('image');
    if (!file || typeof file === 'string') {
      file = null;
      for (const v of form.values()) {
        if (v && typeof v === 'object' && typeof v.size === 'number' && v.size > 0) { file = v; break; }
      }
    }
    if (file && typeof file !== 'string' && file.size > 0) {
      const cache = await caches.open(SHARED_CACHE);
      await cache.put(SHARED_KEY, new Response(file, {
        headers: { 'Content-Type': file.type || 'image/png' }
      }));
    }
  } catch (err) { /* ignore, just redirect */ }
  return Response.redirect(abs('./index.html?shared=1'), 303);
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  if (req.method === 'POST' && url.href === SHARE_ACTION) {
    event.respondWith(handleShare(req));
    return;
  }
  if (req.method !== 'GET') return;
  if (url.pathname === new URL(SHARE_ACTION).pathname) return;

  // 同源 GET：网络优先（保证拿到最新页面），失败时回退缓存；成功则更新缓存
  event.respondWith(
    fetch(req).then((res) => {
      if (res && res.ok) {
        const copy = res.clone();
        caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
      }
      return res;
    }).catch(async () => {
      const cache = await caches.open(CACHE);
      return (await cache.match(req, { ignoreSearch: true })) ||
             (await cache.match(abs('./index.html'))) ||
             (await cache.match(abs('./')));
    })
  );
});
