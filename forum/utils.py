# forum/utils.py
import json
from django.conf import settings
from pywebpush import webpush, WebPushException
from .models import PushSubscription

def send_push_notification(user, title, body, url='/forum/'):
    subscriptions = PushSubscription.objects.filter(user=user)
    
    if not subscriptions.exists():
        return False
    
    success_count = 0
    
    for subscription in subscriptions:
        try:
            subscription_info = {
                "endpoint": subscription.endpoint,
                "keys": {
                    "auth": subscription.auth,
                    "p256dh": subscription.p256dh
                }
            }
            
            payload = json.dumps({
                "title": title,
                "body": body,
                "url": url,
                "icon": "/static/icons/icon-192x192.png"
            })
            
            # Send the notification
            webpush(
                subscription_info=subscription_info,
                data=payload,
                vapid_private_key=settings.WEBPUSH_SETTINGS['VAPID_PRIVATE_KEY'],
                vapid_claims={
                    "sub": f"mailto:{settings.WEBPUSH_SETTINGS['VAPID_ADMIN_EMAIL']}"
                }
            )
            success_count += 1
            print(f"Push sent successfully to {user.username} (subscription {subscription.id})")
            
        except WebPushException as e:
            print(f"Push failed for subscription {subscription.id}: {e}")
            if e.response and e.response.status_code == 410:
                subscription.delete()
                print(f"Removed invalid subscription {subscription.id}")
    
    return success_count > 0