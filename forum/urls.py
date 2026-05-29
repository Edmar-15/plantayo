from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='forum_home'),
    
    path('create-post/', views.create_post, name='create_post'),
    path('upvote/<int:post_id>/', views.toggle_upvote, name='toggle_upvote'),
    path('comment/<int:post_id>/', views.add_comment, name='add_comment'),
    path('delete-post/<int:post_id>/', views.delete_post, name='delete_post'),
    path('get-comments/<int:post_id>/', views.get_comments, name='get_comments'),
    
    # Notification URLs
    path('notifications/get/', views.get_notifications, name='get_notifications'),
    path('notifications/', views.notification_page, name='notifications'),
    path('notifications/mark-read/<int:notification_id>/', views.mark_notification_read, name='mark_notification_read'),
    path('notifications/mark-all-read/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
    
    path('save-subscription/', views.save_subscription, name='save_subscription'),
    
    path('report-post/<int:post_id>/', views.report_post, name='report_post'),
]