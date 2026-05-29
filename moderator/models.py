from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from forum.models import Post, Comment

class ModerationAction(models.Model):
    ACTION_TYPES = (
        ('warning', 'Warning'),
        ('ban', 'Ban'),
        ('post_hide', 'Post Hidden'),
        ('post_delete', 'Post Deleted'),
        ('comment_hide', 'Comment Hidden'),
        ('comment_delete', 'Comment Deleted'),
        ('report_resolve', 'Report Resolved'),
    )
    
    moderator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='moderation_actions')
    target_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_moderation_actions', null=True, blank=True)
    action_type = models.CharField(max_length=20, choices=ACTION_TYPES)
    reason = models.TextField()
    post = models.ForeignKey(Post, on_delete=models.SET_NULL, null=True, blank=True)
    comment = models.ForeignKey(Comment, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.moderator.username} - {self.action_type} - {self.created_at}"

class BannedUser(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='ban_record')
    banned_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bans_issued')
    reason = models.TextField()
    banned_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_permanent = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.user.username} banned by {self.banned_by.username}"
    
    @property
    def is_active(self):
        if self.is_permanent:
            return True
        if self.expires_at and self.expires_at > timezone.now():
            return True
        return False