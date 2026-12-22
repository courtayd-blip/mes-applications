const CACHE='mon-petit-monde-v26';
const FILES=['./','./index.html','./manifest.webmanifest','./icon.svg'];

self.addEventListener('install',event=>{
 event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(FILES)).then(()=>self.skipWaiting()));
});

self.addEventListener('activate',event=>{
 event.waitUntil(
  caches.keys()
   .then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key))))
   .then(()=>self.clients.claim())
 );
});

self.addEventListener('fetch',event=>{
 const request=event.request;
 if(request.method!=='GET')return;

 const isPage=request.mode==='navigate'||new URL(request.url).pathname.endsWith('/index.html');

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

 event.respondWith(
  caches.match(request).then(cached=>cached||fetch(request).then(response=>{
   if(response.ok){
    const copy=response.clone();
    caches.open(CACHE).then(cache=>cache.put(request,copy));
   }
   return response;
  }).catch(()=>caches.match('./index.html')))
 );
});
