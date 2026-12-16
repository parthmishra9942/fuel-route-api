from django.urls import path

from fuel import views

urlpatterns = [
    path("api/route/", views.route_api),
    path("map/", views.route_map),
]
