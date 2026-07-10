from django.contrib import admin

from .models import Preso


@admin.register(Preso)
class PresoAdmin(admin.ModelAdmin):
    list_display = (
        "nome",
        "serie",
        "tempo_minutos",
        "solta_prevista",
        "valor",
        "hora_prisao",
        "hora_solto",
        "estado",
    )
    list_filter = ("serie",)
    search_fields = ("nome", "serie")
    readonly_fields = ("valor", "solta_prevista", "hora_prisao", "criado_em", "atualizado_em")
    ordering = ("-hora_prisao",)

    @admin.display(description="Estado")
    def estado(self, obj):
        return "Solto" if obj.is_solto else "Preso"