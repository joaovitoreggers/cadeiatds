from django.urls import path

from . import views

app_name = "cadeia"

urlpatterns = [
    path("", views.painel, name="painel"),
    path("cadastrar/", views.cadastrar, name="cadastrar"),
    path("painel.json", views.painel_json, name="painel_json"),
    path("preso/<int:preso_id>/ajustar/", views.ajustar_tempo, name="ajustar_tempo"),
    path("preso/<int:preso_id>/soltar/", views.soltar, name="soltar"),
    path("login/", views.login, name="login"),
    path("logout/", views.logout, name="logout"),
]