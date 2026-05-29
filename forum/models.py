from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class Post(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posts')
    content = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='post_images/', blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    is_reported = models.BooleanField(default=False)
    reported_at = models.DateTimeField(null=True, blank=True)
    reported_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reported_posts')
    is_hidden = models.BooleanField(default=False)
    hidden_at = models.DateTimeField(null=True, blank=True)
    hidden_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='hidden_posts')
    
    def __str__(self):
        return f"{self.user.username} - {self.created_at}"
    
    @property
    def upvote_count(self):
        return self.upvotes.count()
    
    @property
    def comment_count(self):
        return self.comments.count()
    
    class Meta:
        ordering = ['-created_at']

class Upvote(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='upvotes')
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='upvotes')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'post']

class Comment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Moderator fields
    is_reported = models.BooleanField(default=False)
    is_hidden = models.BooleanField(default=False)
    
    def __str__(self):
        return f"{self.user.username} on {self.post.id}"
    
    class Meta:
        ordering = ['created_at']
        
class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('upvote', 'Upvote'),
        ('comment', 'Comment'),
        ('warning', 'Warning'),
        ('ban', 'Ban'),
        ('post_deleted', 'Post Deleted'),
        ('comment_deleted', 'Comment Deleted'),
    )
    
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications', null=True, blank=True)
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    message_override = models.TextField(blank=True, null=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.sender.username if self.sender else 'System'} {self.notification_type}"
    
    @property
    def message(self):
        if self.message_override:
            return self.message_override
        
        if self.notification_type == 'upvote':
            return f"{self.sender.username} upvoted your post"
        elif self.notification_type == 'comment':
            if self.comment:
                return f"{self.sender.username} commented: '{self.comment.content[:50]}...'"
            return f"{self.sender.username} commented on your post"
        elif self.notification_type == 'warning':
            return self.message_override or "You have received a warning from a moderator"
        elif self.notification_type == 'ban':
            return self.message_override or "Your account has been banned"
        elif self.notification_type == 'post_deleted':
            return f"Your post has been removed by a moderator: {self.message_override or 'Violates community guidelines'}"
        elif self.notification_type == 'comment_deleted':
            return f"Your comment has been removed by a moderator: {self.message_override or 'Violates community guidelines'}"
        return "You have a new notification"
    
class PushSubscription(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='push_subscriptions')
    endpoint = models.URLField(max_length=500)
    auth = models.CharField(max_length=255)
    p256dh = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'endpoint']
    
    def __str__(self):
        return f"{self.user.username} - {self.endpoint[:50]}"