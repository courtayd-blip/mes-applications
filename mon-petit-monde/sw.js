const CACHE='mon-petit-monde-v37';
const CACHE_PREFIX='mon-petit-monde-';
const FILES=['./','./index.html','./games.js','./manifest.webmanifest','./icon.svg'];

self.addEventListener('install',event=>{
 event.waitUntil(
  caches.open(CACHE)
   .then(cache=>cache.addAll(FILES))
   .then(()=>self.skipWaiting())
 );
});

self.addEventListener('activate',event=>{
 event.waitUntil(
  caches.keys()
   .then(keys=>Promise.all(
    keys
     .filter(key=>key.startsWith(CACHE_PREFIX)&&key!==CACHE)
     .map(key=>caches.delete(key))
   ))
   .then(()=>self.clients.claim())
 );
});

self.addEventListener('fetch',event=>{
 const request=event.request;
 if(request.method!=='GET')return;

 const url=new URL(request.url);
 if(url.origin!==self.location.origin)return;

 const isPage=request.mode==='navigate'||url.pathname.endsWith('/index.html');

 if(isPage){
  event.respondWith(
   fetch(request,{cache:'no-store'}).then(response=>{
    if(response.ok){
     const copy=response.clone();
     caches.open(CACHE).then(cache=>cache.put(request,copy));
    }
    return response;
   }).catch(()=>caches.match(request).then(cached=>cached||caches.match('./index.html')))
  );
  return;
 }

 const isAppCode=/\\.(js|css)(\\?|$)/i.test(url.pathname+url.search);
 event.respondWith(
  (isAppCode?fetch(request,{cache:'no-store'}).then(response=>{
    if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(request,copy));}
    return response;
   }).catch(()=>caches.match(request))
   :caches.match(request).then(cached=>{
    if(cached)return cached;
    return fetch(request).then(response=>{
     if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(request,copy));}
     return response;
    });
   })
  ).then(response=>response||caches.match('./index.html'))
 );
});
