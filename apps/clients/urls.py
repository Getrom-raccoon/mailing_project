from django.urls import path

app_name = 'clients'

urlpatterns = [
    path('', lambda request: None, name='temp'),
]