from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Count, Q
from .models import Post, Upvote, Comment, Notification
from .forms import PostForm, CommentForm
from django.conf import settings
from .utils import send_push_notification
from django.utils.timezone import localtime
from django.utils import timezone
from django.contrib.auth.models import User


@login_required
def home(request):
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
    
    if filter_type == 'popular':
        posts = Post.objects.annotate(
            upvote_count_annotated=Count('upvotes')
        ).order_by('-upvote_count_annotated', '-created_at')
    else:
        posts = Post.objects.all().order_by('-created_at')
        
    for post in posts:
        post.user_has_upvoted = Upvote.objects.filter(
            post=post,
            user=request.user
        ).exists()
    
    post_form = PostForm()
    unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    vapid_public_key = settings.WEBPUSH_SETTINGS.get('VAPID_PUBLIC_KEY', '')
    
    return render(request, 'forum/home.html', {
        'posts': posts,
        'post_form': post_form,
        'current_filter': filter_type,
        'unread_count': unread_count,
        'WEBPUSH_VAPID_PUBLIC_KEY': vapid_public_key,
    })

@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.user = request.user
            
            if post.content is None:
                post.content = ''
            
            post.save()
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'post_id': post.id,
                    'username': post.user.username,
                    'content': post.content,
                    'created_at': post.created_at.strftime("%B %d, %Y at %I:%M %p"),
                    'image_url': post.image.url if post.image else None,
                    'user_initial': post.user.username[0].upper(),
                })
            return redirect('home')
        else:
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'error': list(form.errors.values())[0][0] if form.errors else "Invalid form data"
                }, status=400)
            return redirect('home')
    
    return redirect('home')

@login_required
def toggle_upvote(request, post_id):
    if request.method == 'POST':
        post = get_object_or_404(Post, id=post_id)
        upvote, created = Upvote.objects.get_or_create(
            user=request.user,
            post=post
        )
        
        if not created:
            upvote.delete()
            upvoted = False
            
            Notification.objects.filter(
                recipient=post.user,
                sender=request.user,
                post=post,
                notification_type='upvote'
            ).delete()
        else:
            upvoted = True

            if post.user != request.user:
                Notification.objects.create(
                    recipient=post.user,
                    sender=request.user,
                    notification_type='upvote',
                    post=post
                )

                try:
                    success = send_push_notification(
                        user=post.user,
                        title='New Upvote! 🌱',
                        body=f'{request.user.username} upvoted your post',
                        url=f'/forum/?post={post.id}'
                    )
                    if success:
                        print("Push notification sent!")
                    else:
                        print("No push subscriptions found for user")
                except Exception as e:
                    print(f"Push error: {e}")
        
        return JsonResponse({
            'success': True,
            'upvoted': upvoted,
            'upvote_count': post.upvote_count
        })
    
    return JsonResponse({'success': False}, status=400)

@login_required
def add_comment(request, post_id):
    if request.method == 'POST':
        post = get_object_or_404(Post, id=post_id)
        form = CommentForm(request.POST)
        
        if form.is_valid():
            comment = form.save(commit=False)
            comment.user = request.user
            comment.post = post
            comment.save()

            if post.user != request.user:
                Notification.objects.create(
                    recipient=post.user,
                    sender=request.user,
                    notification_type='comment',
                    post=post,
                    comment=comment
                )

                try:
                    success = send_push_notification(
                        user=post.user,
                        title='New Comment! ',
                        body=f'{request.user.username} commented on your post',
                        url=f'/forum/?post={post.id}'
                    )
                    if success:
                        print("Push notification sent!")
                    else:
                        print("No push subscriptions found for user")
                except Exception as e:
                    print(f"Push error: {e}")
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'comment_id': comment.id,
                    'username': comment.user.username,
                    'content': comment.content,
                    'created_at': comment.created_at.strftime("%B %d, %Y at %I:%M %p"),
                    'user_initial': comment.user.username[0].upper(),
                })
        
        return redirect('home')
    
    return redirect('home')

@login_required
def delete_post(request, post_id):
    if request.method == 'POST':
        post = get_object_or_404(Post, id=post_id)
        if post.user == request.user:
            post.delete()
            return JsonResponse({'success': True})
    
    return JsonResponse({'success': False}, status=403)

@login_required
def get_comments(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    comments = post.comments.all()
    
    comments_data = [{
        'id': comment.id,
        'username': comment.user.username,
        'content': comment.content,
        'created_at': localtime(comment.created_at).strftime("%B %d, %Y at %I:%M %p"),
        'user_initial': comment.user.username[0].upper(),
    } for comment in comments]
    
    return JsonResponse({'comments': comments_data})

@login_required
def get_notifications(request):
    
    notifications = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    )[:20]
    
    notifications_data = [{
        'id': n.id,
        'message': n.message,
        'type': n.notification_type,
        'post_id': n.post.id if n.post else None,
        'created_at': n.created_at.strftime("%H:%M:%S"),
    } for n in notifications]
    
    return JsonResponse({
        'count': notifications.count(),
        'notifications': notifications_data
    })

@login_required
def notification_page(request):
    
    notifications = Notification.objects.filter(recipient=request.user)[:50]
    return render(request, 'forum/notifications.html', {
        'notifications': notifications
    })

@login_required
def mark_notification_read(request, notification_id):

    if request.method == 'POST':
        notification = get_object_or_404(Notification, id=notification_id, recipient=request.user)
        notification.is_read = True
        notification.save()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False}, status=400)

@login_required
def mark_all_notifications_read(request):

    if request.method == 'POST':
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return JsonResponse({'success': True})
    return JsonResponse({'success': False}, status=400)

import json
from .models import PushSubscription

@login_required
def save_subscription(request):

    if request.method == 'POST':
        try:
            data = json.loads(request.body)

            subscription, created = PushSubscription.objects.update_or_create(
                user=request.user,
                endpoint=data['endpoint'],
                defaults={
                    'auth': data['keys']['auth'],
                    'p256dh': data['keys']['p256dh']
                }
            )

            PushSubscription.objects.filter(user=request.user).exclude(id=subscription.id).delete()
            
            return JsonResponse({'success': True, 'created': created})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)
    
    return JsonResponse({'success': False}, status=400)

def report_post(request, post_id):

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return JsonResponse({'success': False, 'error': 'Not authenticated'})
        
        try:

            import json
            data = json.loads(request.body) if request.body else {}
            reason = data.get('reason', 'No reason provided')
            
            post = get_object_or_404(Post, id=post_id)

            if post.user == request.user:
                return JsonResponse({'success': False, 'error': 'You cannot report your own post'})

            if post.is_reported:
                return JsonResponse({'success': False, 'error': 'This post has already been reported'})
            
            post.is_reported = True
            post.reported_at = timezone.now()
            post.reported_by = request.user
            post.save()
            staff_users = User.objects.filter(is_staff=True)
            
            for staff in staff_users:
                Notification.objects.create(
                    recipient=staff,
                    sender=request.user,
                    notification_type='warning',
                    post=post,
                    message_override=f"Post by {post.user.username} has been reported.\nReason: {reason}\nReported by: {request.user.username}"
                )
            
            return JsonResponse({'success': True, 'message': 'Post reported to moderators'})
        except Post.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Post not found'})
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Invalid request format'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False, 'error': 'Invalid method'})