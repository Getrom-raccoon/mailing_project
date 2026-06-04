from django.urls import path
from . import views

app_name = 'mail_messages'

urlpatterns = [
    path('', views.MessageListView.as_view(), name='list'),
    path('<int:pk>/', views.MessageDetailView.as_view(), name='detail'),
    path('create/', views.MessageCreateView.as_view(), name='create'),
    path('<int:pk>/update/', views.MessageUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.MessageDeleteView.as_view(), name='delete'),
]