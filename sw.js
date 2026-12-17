const CACHE="mon-quotidien-v40-rest-days-electric-blue";
const FILES=["./","./index.html","./manifest.webmanifest","./icon.svg"];
self.addEventListener("install",event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(FILES)).then(()=>self.skipWaiting())));
self.addEventListener("activate",event=>event.waitUntil(Promise.all([
 caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith("mon-quotidien-")&&key!==CACHE).map(key=>caches.delete(key)))),
 self.clients.claim()
])));
self.addEventListener("push",event=>{
 let data={};
 try{data=event.data?event.data.json():{}}catch{data={body:event.data?.text()||""}}
 const title=data.title||"Mon Quotidien";
 event.waitUntil(self.registration.showNotification(title,{body:data.body||"Tu as un rappel dans Mon Quotidien.",icon:"./icon.svg",badge:"./icon.svg",tag:data.tag||"mon-quotidien",data:{url:data.url||"./"}}));
});
self.addEventListener("notificationclick",event=>{
 event.notification.close();
 const target=event.notification.data?.url||"./";
 event.waitUntil(self.clients.matchAll({type:"window",includeUncontrolled:true}).then(list=>{
  for(const client of list){if("focus"in client)return client.focus()}
  return self.clients.openWindow(target);
 }));
});
self.addEventListener("fetch",event=>{
 if(event.request.method==="GET")event.respondWith((event.request.mode==="navigate"?fetch(event.request).then(networkResponse=>{const copy=networkResponse.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));return networkResponse;}).catch(()=>caches.match(event.request).then(response=>response||caches.match("./index.html"))):caches.match(event.request).then(response=>response||fetch(event.request).then(networkResponse=>{
  const copy=networkResponse.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));return networkResponse;
 }).catch(()=>caches.match("./index.html")))));
});
