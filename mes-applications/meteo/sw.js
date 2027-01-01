const CACHE='meteo-premium-v15';
const FILES=['./','./index.html','./manifest.webmanifest','./icon.svg'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(FILES)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith('meteo-premium-')&&key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET')return;
 const url=new URL(event.request.url);
 if(url.origin!==self.location.origin)return;
 if(event.request.mode==='navigate'){
  event.respondWith(fetch(event.request).then(response=>{if(response.ok)caches.open(CACHE).then(cache=>cache.put(event.request,response.clone()));return response}).catch(()=>caches.match(event.request)));
  return;
 }
 event.respondWith(caches.match(event.request).then(cached=>cached||fetch(event.request)));
});
self.addEventListener('push',event=>{
 let payload={title:'Alerte météo',body:'Un phénomène météo est prévu près de ta position.',url:'./',tag:'meteo-alert'};
 try{if(event.data)payload={...payload,...event.data.json()}}catch(_){try{payload.body=event.data.text()}catch(__){}}
 event.waitUntil(self.registration.showNotification(payload.title||'Alerte météo',{
  body:payload.body||'Consulte les prévisions locales.',
  icon:'./icon.svg',badge:'./icon.svg',tag:payload.tag||'meteo-alert',
  data:{url:payload.url||'./'},renotify:true,vibrate:[250,100,250]
 }));
});
self.addEventListener('notificationclick',event=>{
 event.notification.close();
 const target=new URL(event.notification.data?.url||'./',self.location.origin).href;
 event.waitUntil(clients.matchAll({type:'window',includeUncontrolled:true}).then(list=>{
  for(const client of list){if(new URL(client.url).origin===self.location.origin){client.navigate(target);return client.focus()}}
  return clients.openWindow(target);
 }));
});