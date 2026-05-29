from django.urls import path
from . import views

urlpatterns = [
    path('', views.moderator_home, name='moderator_home'),
    path('delete-post/<int:post_id>/', views.moderator_delete_post, name='moderator_delete_post'),
    path('delete-comment/<int:comment_id>/', views.moderator_delete_comment, name='moderator_delete_comment'),
    path('warn-user/<int:user_id>/', views.moderator_warn_user, name='moderator_warn_user'),
    path('ban-user/<int:user_id>/', views.moderator_ban_user, name='moderator_ban_user'),
    path('hide-post/<int:post_id>/', views.moderator_hide_post, name='moderator_hide_post'),
    path('resolve-report/<int:post_id>/', views.resolve_report, name='resolve_report'),
    path('reported-posts/', views.get_reported_posts, name='get_reported_posts'),
    ]