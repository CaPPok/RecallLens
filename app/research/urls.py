from django.urls import path

from . import views

app_name = 'research'

urlpatterns = [
    path('', views.index, name='index'),
    path('data-quality/', views.data_quality, name='data_quality'),
    path('eda/', views.eda, name='eda'),
    path('evaluation/', views.evaluation, name='evaluation'),
    path('figure/<path:name>', views.figure, name='figure'),
]
