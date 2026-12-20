const CACHE='mes-applications-hub-v79-nas-power-tiles-nas-controls-nas-scroll-fix';
const CORE=['./','./index.html','./manifest.webmanifest','./icon-v2.svg'];
self.addEventListener('install',event=>{
 event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(CORE)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',event=>{
 event.waitUntil(Promise.all([
  // Cache Storage is shared by all apps on the same origin. Only remove
  // previous caches owned by this dashboard, never another app's caches.
  caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith('mes-applications-hub-')&&key!==CACHE).map(key=>caches.delete(key)))),
  self.clients.claim()
 ]));
});

self.addEventListener('push',event=>{
 let data={};
 try{data=event.data?event.data.json():{}}catch{data={body:event.data?.text()||''}}
 const title=data.title||'Mes applications';
 event.waitUntil(self.registration.showNotification(title,{
  body:data.body||'Une connexion de tes applications a changé.',
  icon:'./icon-v2.svg',badge:'./icon-v2.svg',
  tag:data.tag||'infrastructure-alert',
  data:{url:data.url||'./'}
 }));
});
self.addEventListener('notificationclick',event=>{
 event.notification.close();
 const target=event.notification.data?.url||'./';
 event.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(list=>{
  for(const client of list){if('focus'in client)return client.focus()}
  return self.clients.openWindow(target);
 }));
});
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET'||new URL(event.request.url).origin!==self.location.origin)return;
 if(event.request.mode==='navigate'){
  event.respondWith(fetch(event.request,{cache:'no-store'}).then(response=>{
   if(response&&response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));}
   return response;
  }).catch(()=>caches.match(event.request).then(cached=>cached||caches.match('./index.html'))));
 }
});
