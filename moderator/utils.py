# moderator/utils.py
from forum.models import PushSubscription
from forum.utils import send_push_notification as forum_send_push
import logging

logger = logging.getLogger(__name__)

def send_moderator_push_notification(user, title, body, extra_data=None):
    try:
        print(f"[DEBUG] Sending push to {user.username}")
        print(f"[DEBUG] Title: {title}, Body: {body}")

        url = extra_data.get('url', '/forum/') if extra_data else '/forum/'
        
        result = forum_send_push(
            user=user,     
            title=title,
            body=body,
            url=url
        )
        
        print(f"[DEBUG] forum_send_push result: {result}")
        
        if result:
            print(f"[DEBUG] Push notification sent successfully to {user.username}")
        else:
            print(f"[DEBUG] No subscriptions found or push failed for {user.username}")
        
        return result
        
    except Exception as e:
        print(f"[ERROR] Error in send_moderator_push_notification: {e}")
        import traceback
        traceback.print_exc()
        return False

def create_moderation_notification(user, sender, notification_type, post=None, comment=None, message_override=None):
    from forum.models import Notification
    
    try:
        notification = Notification.objects.create(
            recipient=user,
            sender=sender,
            notification_type=notification_type,
            post=post,
            comment=comment,
            message_override=message_override
        )
        logger.info(f"Moderation notification created for {user.username}: {notification_type}")
        return notification
    except Exception as e:
        logger.error(f"Error creating moderation notification: {e}")
        return None

def log_moderation_action(moderator, target_user, action_type, reason, post=None, comment=None):
    try:
        from .models import ModerationAction
        
        action = ModerationAction.objects.create(
            moderator=moderator,
            target_user=target_user,
            action_type=action_type,
            reason=reason,
            post=post,
            comment=comment
        )
        logger.info(f"Moderation action logged: {moderator.username} -> {action_type} on {target_user.username if target_user else 'None'}")
        return action
    except Exception as e:
        logger.error(f"Error logging moderation action: {e}")
        return None

def get_user_moderation_history(user, limit=10):
    try:
        from .models import ModerationAction
        return ModerationAction.objects.filter(target_user=user).order_by('-created_at')[:limit]
    except Exception as e:
        logger.error(f"Error getting moderation history: {e}")
        return []

def is_user_banned(user):
    try:
        from .models import BannedUser
        from django.utils import timezone
        
        ban_record = BannedUser.objects.filter(user=user).first()
        
        if not ban_record:
            return False, None

        if not ban_record.is_permanent and ban_record.expires_at:
            if ban_record.expires_at < timezone.now():
                return False, None
        
        return True, ban_record
    except Exception as e:
        logger.error(f"Error checking user ban status: {e}")
        return False, None