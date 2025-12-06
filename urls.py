from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Create a router for ViewSets
router = DefaultRouter()
router.register(r'players', views.PlayerViewSet)

# URL patterns
urlpatterns = [
    path('', include(router.urls)),
    path('matchmaking/start/', views.matchmaking_start, name='matchmaking_start'),
    path('game/<int:game_id>/state/', views.get_game_state, name='get_game_state'),
    path('game/submit-answer/', views.submit_answer, name='submit_answer'),
]
