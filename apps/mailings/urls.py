from django.urls import path

app_name = 'mailings'

urlpatterns = [
    path('', lambda request: None, name='temp'),
]