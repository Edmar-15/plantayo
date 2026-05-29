# config/pwa_views.py
import json
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
def manifest_view(request):
    manifest_data = {
        "name": "Plantayo Forum",
        "short_name": "Plantayo",
        "description": "Connect and discuss on Plantayo Forum",
        "start_url": "/",
        "display": "standalone",
        "theme_color": "#1b5e20",
        "background_color": "#ffffff",
        "orientation": "portrait",
        "scope": "/",
        "icons": [
            {
                "src": "/static/icons/icon-72x72.png",
                "sizes": "72x72",
                "type": "image/png"
            },
            {
                "src": "/static/icons/icon-96x96.png",
                "sizes": "96x96",
                "type": "image/png"
            },
            {
                "src": "/static/icons/icon-128x128.png",
                "sizes": "128x128",
                "type": "image/png"
            },
            {
                "src": "/static/icons/icon-144x144.png",
                "sizes": "144x144",
                "type": "image/png"
            },
            {
                "src": "/static/icons/icon-152x152.png",
                "sizes": "152x152",
                "type": "image/png"
            },
            {
                "src": "/static/icons/icon-192x192.png",
                "sizes": "192x192",
                "type": "image/png"
            },
            {
                "src": "/static/icons/icon-384x384.png",
                "sizes": "384x384",
                "type": "image/png"
            },
            {
                "src": "/static/icons/icon-512x512.png",
                "sizes": "512x512",
                "type": "image/png"
            }
        ]
    }
    
    return JsonResponse(manifest_data)

@csrf_exempt
def service_worker_view(request):
    sw_code = r'''
const CACHE_NAME = 'plantayo-v1';

const urlsToCache = [
    '/',
    '/static/css/style.css',
    '/static/css/home.css',
];

self.addEventListener('install', event => {
    console.log('[Service Worker] Installing...');
    
    if (urlsToCache.length > 0) {
        event.waitUntil(
            caches.open(CACHE_NAME)
                .then(cache => {
                    console.log('[Service Worker] Attempting to cache files');
                    return Promise.allSettled(
                        urlsToCache.map(url => {
                            return cache.add(url).catch(err => {
                                console.log(`[Service Worker] Failed to cache ${url}:`, err);
                                return Promise.resolve();
                            });
                        })
                    );
                })
                .then(() => {
                    console.log('[Service Worker] Caching complete');
                    return self.skipWaiting();
                })
                .catch(err => {
                    console.log('[Service Worker] Cache error:', err);
                    return self.skipWaiting();
                })
        );
    } else {
        event.waitUntil(self.skipWaiting());
    }
});

self.addEventListener('activate', event => {
    console.log('[Service Worker] Activating...');
    
    event.waitUntil(
        Promise.all([
            caches.keys().then(keyList => {
                return Promise.all(keyList.map(key => {
                    if (key !== CACHE_NAME) {
                        console.log('[Service Worker] Removing old cache', key);
                        return caches.delete(key);
                    }
                }));
            }),
            self.clients.claim()
        ]).then(() => {
            console.log('[Service Worker] Activated and claimed all clients');
            return self.clients.matchAll({type: 'window'});
        }).then(clients => {
            clients.forEach(client => {
                client.postMessage({
                    type: 'SW_ACTIVATED',
                    message: 'Service worker is ready for push'
                });
            });
        })
    );
});

self.addEventListener('fetch', event => {
    event.respondWith(
        fetch(event.request)
            .then(response => {
                if (response && response.status === 200 && event.request.method === 'GET') {
                    const responseToCache = response.clone();
                    caches.open(CACHE_NAME)
                        .then(cache => {
                            cache.put(event.request, responseToCache);
                        })
                        .catch(err => console.log('Cache store error:', err));
                }
                return response;
            })
            .catch(() => {
                return caches.match(event.request)
                    .then(response => {
                        if (response) {
                            return response;
                        }
                        if (event.request.mode === 'navigate') {
                            return new Response(
                                '<html><body><h1>Offline</h1><p>Please check your internet connection.</p></body></html>',
                                {
                                    status: 200,
                                    headers: new Headers({
                                        'Content-Type': 'text/html'
                                    })
                                }
                            );
                        }
                        return new Response('Offline', { status: 200 });
                    });
            })
    );
});

self.addEventListener('push', event => {
    console.log('[Service Worker] Push notification received at:', new Date().toISOString());
    console.log('[Service Worker] Raw data:', event.data ? event.data.text() : 'No data');
    
    let data = {
        title: 'Plantayo',
        body: 'New update available',
        icon: '/static/icons/icon-192x192.png',
        url: '/'
    };
    
    if (event.data) {
        try {
            const jsonData = event.data.json();
            console.log('[Service Worker] Parsed JSON data:', jsonData);

            if (jsonData.head) {
                data.title = jsonData.head;
            }
            if (jsonData.body) {
                data.body = jsonData.body;
            }
            if (jsonData.url) {
                data.url = jsonData.url;
            }
            if (jsonData.icon) {
                data.icon = jsonData.icon;
            }
        } catch(e) {
            console.log('[Service Worker] Failed to parse JSON:', e);
            const textData = event.data.text();
            console.log('[Service Worker] Text data:', textData);
            
            try {
                const parsed = JSON.parse(textData);
                data = {...data, ...parsed};
            } catch(e2) {
                data.body = textData;
            }
        }
    }
    
    console.log('[Service Worker] Showing notification with:', data);
    
    const options = {
        body: data.body,
        icon: data.icon || '/static/icons/icon-192x192.png',
        badge: '/static/icons/icon-72x72.png',
        vibrate: [200, 100, 200],
        data: {
            url: data.url || '/forum/',
        },
        actions: [
            {
                action: 'open',
                title: 'Open'
            }
        ],
        requireInteraction: true,
        tag: 'plantayo-notification' 
    };
    
    event.waitUntil(
        self.registration.showNotification(data.title, options)
            .then(() => console.log('[Service Worker] Notification shown successfully'))
            .catch(err => console.error('[Service Worker] Error showing notification:', err))
    );
});

self.addEventListener('notificationclick', event => {
    event.notification.close();
    
    if (event.action === 'open' || !event.action) {
        event.waitUntil(
            clients.matchAll({type: 'window'})
                .then(windowClients => {
                    for (let client of windowClients) {
                        if (client.url === event.notification.data.url && 'focus' in client) {
                            return client.focus();
                        }
                    }
                    if (clients.openWindow) {
                        return clients.openWindow(event.notification.data.url);
                    }
                })
        );
    }
});

self.addEventListener('message', event => {
    if (event.data && event.data.type === 'CLAIM_CLIENTS') {
        self.clients.claim().then(() => {
            console.log('[Service Worker] Clients claimed on request');
        });
    }
});
'''
    
    return HttpResponse(sw_code, content_type='application/javascript')