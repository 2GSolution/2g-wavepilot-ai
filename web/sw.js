self.addEventListener('push',event=>{let data={};try{data=event.data.json();}catch{}event.waitUntil(self.registration.showNotification(data.title||'Radio Scout',{body:data.body||'',tag:data.tag||'radio-scout',data:{url:self.location.origin+'/'}}));});
self.addEventListener('notificationclick',event=>{event.notification.close();event.waitUntil(clients.openWindow(self.location.origin+'/'));});
