from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Count, Q
from forum.models import Post, Upvote, Comment, Notification, PushSubscription
from forum.forms import PostForm, CommentForm
from django.conf import settings
from django.utils.timezone import localtime
from django.contrib.auth.models import User
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
import json

from .utils import (
    send_moderator_push_notification,
    create_moderation_notification,
    log_moderation_action,
    is_user_banned
)

try:
    from .models import ModerationAction, BannedUser
except ImportError:
    ModerationAction = None
    BannedUser = None

@login_required
def moderator_home(request):

    post_id = request.GET.get('post')
    
    if post_id:

        post = get_object_or_404(Post, id=post_id)
        comments = post.comments.all().order_by('-created_at')
        
        return render(request, 'forum/post_detail.html', {
            'post': post,
            'comments': comments,
            'post_form': PostForm(),
            'current_filter': 'latest',
            'unread_count': Notification.objects.filter(recipient=request.user, is_read=False).count(),
            'WEBPUSH_VAPID_PUBLIC_KEY': settings.WEBPUSH_SETTINGS.get('VAPID_PUBLIC_KEY', ''),
        })
    
    filter_type = request.GET.get('filter', 'latest')
    

    if filter_type == 'reported' and request.user.is_staff:
        posts = Post.objects.filter(is_reported=True, is_hidden=False).order_by('-reported_at', '-created_at')
    elif filter_type == 'popular':
        posts = Post.objects.filter(is_hidden=False).annotate(
            upvote_count_annotated=Count('upvotes')
        ).order_by('-upvote_count_annotated', '-created_at')
    else:  
        posts = Post.objects.filter(is_hidden=False).order_by('-created_at')
        
    for post in posts:
        post.user_has_upvoted = Upvote.objects.filter(
            post=post,
            user=request.user
        ).exists()

        post.is_reported = getattr(post, 'is_reported', False)
    
    post_form = PostForm()

    unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()

    vapid_public_key = settings.WEBPUSH_SETTINGS.get('VAPID_PUBLIC_KEY', '')
    
    return render(request, 'moderator/home.html', {
        'posts': posts,
        'post_form': post_form,
        'current_filter': filter_type,
        'unread_count': unread_count,
        'WEBPUSH_VAPID_PUBLIC_KEY': vapid_public_key,
    })

@staff_member_required
def moderator_delete_post(request, post_id):

    if request.method == 'POST':
        try:
            post = get_object_or_404(Post, id=post_id)
            user = post.user
             
            notification = create_moderation_notification(
                user=user,
                sender=request.user,
                notification_type='post_deleted',
                post=post,
                message_override=f"Your post has been deleted by moderator {request.user.username}"
            )

            send_moderator_push_notification(
                user=user,
                title="Post Deleted by Moderator",
                body=f'Your post has been deleted by moderator {request.user.username}',
                extra_data={
                    'tag': 'moderator_action',
                    'url': '/forum/',
                    'notification_id': notification.id if notification else None,
                    'type': 'moderator_action'
                }
            )

            log_moderation_action(
                moderator=request.user,
                target_user=user,
                action_type='post_delete',
                reason="Post deleted by moderator",
                post=post
            )
            
            post.delete()
            return JsonResponse({'success': True})
        except Post.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Post not found'})
        except Exception as e:
            print(f"Error in moderator_delete_post: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Invalid method'})

@staff_member_required
def moderator_delete_comment(request, comment_id):

    if request.method == 'POST':
        try:
            comment = get_object_or_404(Comment, id=comment_id)
            user = comment.user

            notification = create_moderation_notification(
                user=user,
                sender=request.user,
                notification_type='comment_deleted',
                post=comment.post,
                comment=comment,
                message_override=f"Your comment has been deleted by moderator {request.user.username}"
            )

            send_moderator_push_notification(
                user=user,
                title="Comment Deleted by Moderator",
                body=f'Your comment has been deleted by moderator {request.user.username}',
                extra_data={
                    'tag': 'moderator_action',
                    'url': '/forum/',
                    'notification_id': notification.id if notification else None,
                    'type': 'moderator_action'
                }
            )
            
            log_moderation_action(
                moderator=request.user,
                target_user=user,
                action_type='comment_delete',
                reason="Comment deleted by moderator",
                comment=comment
            )
            
            comment.delete()
            return JsonResponse({'success': True})
        except Comment.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Comment not found'})
        except Exception as e:
            print(f"Error in moderator_delete_comment: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Invalid method'})

@staff_member_required
@csrf_exempt
def moderator_warn_user(request, user_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            reason = data.get('reason', 'No reason provided')
            warned_user = get_object_or_404(User, id=user_id)

            notification = create_moderation_notification(
                user=warned_user,
                sender=request.user,
                notification_type='warning',
                message_override=f"You have received a warning from moderator {request.user.username}: {reason}"
            )

            send_moderator_push_notification(
                user=warned_user,
                title="Warning from Moderator",
                body=f'You have received a warning: {reason[:100]}',
                extra_data={
                    'tag': 'moderator_warning',
                    'url': '/forum/',
                    'notification_id': notification.id if notification else None,
                    'type': 'warning'
                }
            )

            log_moderation_action(
                moderator=request.user,
                target_user=warned_user,
                action_type='warning',
                reason=reason
            )
            
            return JsonResponse({
                'success': True, 
                'message': f'Warning sent to {warned_user.username}'
            })
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'User not found'})
        except Exception as e:
            print(f"Error in moderator_warn_user: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Invalid method'})

@staff_member_required
@csrf_exempt
def moderator_ban_user(request, user_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            reason = data.get('reason', 'No reason provided')
            banned_user = get_object_or_404(User, id=user_id)

            is_banned, ban_record = is_user_banned(banned_user)
            if is_banned:
                return JsonResponse({'success': False, 'error': 'User is already banned'})

            if BannedUser:
                BannedUser.objects.create(
                    user=banned_user,
                    banned_by=request.user,
                    reason=reason,
                    is_permanent=True
                )

            banned_user.is_active = False
            banned_user.save()

            posts_deleted = Post.objects.filter(user=banned_user).count()
            Post.objects.filter(user=banned_user).delete()

            comments_deleted = Comment.objects.filter(user=banned_user).count()
            Comment.objects.filter(user=banned_user).delete()
            
            notification = create_moderation_notification(
                user=banned_user,
                sender=request.user,
                notification_type='ban',
                message_override=f"You have been banned from the platform by moderator {request.user.username}. Reason: {reason}"
            )

            send_moderator_push_notification(
                user=banned_user,
                title="Account Banned",
                body=f'Your account has been banned. Reason: {reason[:100]}',
                extra_data={
                    'tag': 'moderator_ban',
                    'url': '/logout/',
                    'notification_id': notification.id if notification else None,
                    'type': 'ban'
                }
            )

            log_moderation_action(
                moderator=request.user,
                target_user=banned_user,
                action_type='ban',
                reason=reason
            )
            
            return JsonResponse({
                'success': True, 
                'message': f'{banned_user.username} has been banned. {posts_deleted} posts and {comments_deleted} comments removed.',
                'posts_deleted': posts_deleted,
                'comments_deleted': comments_deleted
            })
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'User not found'})
        except Exception as e:
            print(f"Error in moderator_ban_user: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Invalid method'})

@staff_member_required
def moderator_hide_post(request, post_id):
    if request.method == 'POST':
        try:
            post = get_object_or_404(Post, id=post_id)
            post.is_hidden = True
            post.hidden_at = timezone.now()
            post.hidden_by = request.user
            post.save()

            notification = create_moderation_notification(
                user=post.user,
                sender=request.user,
                notification_type='post_deleted',
                post=post,
                message_override=f"Your post has been hidden by moderator {request.user.username} for review"
            )

            send_moderator_push_notification(
                user=post.user,
                title="Post Hidden by Moderator",
                body=f'Your post has been hidden for review by moderator {request.user.username}',
                extra_data={
                    'tag': 'moderator_action',
                    'url': '/forum/',
                    'notification_id': notification.id if notification else None,
                    'type': 'moderator_action'
                }
            )

            log_moderation_action(
                moderator=request.user,
                target_user=post.user,
                action_type='post_hide',
                reason="Post hidden by moderator",
                post=post
            )
            
            return JsonResponse({'success': True})
        except Post.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Post not found'})
        except Exception as e:
            print(f"Error in moderator_hide_post: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Invalid method'})

@staff_member_required
def resolve_report(request, post_id):

    if request.method == 'POST':
        try:
            post = get_object_or_404(Post, id=post_id)
            post.is_reported = False
            post.reported_at = None
            post.reported_by = None
            post.save()

            log_moderation_action(
                moderator=request.user,
                target_user=None,  
                action_type='report_resolve',
                reason="Report resolved by moderator",
                post=post
            )
            
            return JsonResponse({'success': True})
        except Post.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Post not found'})
        except Exception as e:
            print(f"Error in resolve_report: {e}")
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Invalid method'})

@staff_member_required
def get_reported_posts(request):
    reported_posts = Post.objects.filter(is_reported=True, is_hidden=False)
    posts_data = []
    
    for post in reported_posts:
        posts_data.append({
            'id': post.id,
            'content': post.content[:200] if post.content else '',
            'username': post.user.username,
            'user_id': post.user.id,
            'created_at': post.created_at.strftime("%Y-%m-%d %H:%M"),
            'reported_at': post.reported_at.strftime("%Y-%m-%d %H:%M") if post.reported_at else None,
            'reported_by': post.reported_by.username if post.reported_by else None,
            'image_url': post.image.url if post.image else None,
        })
    
    return JsonResponse({'posts': posts_data})