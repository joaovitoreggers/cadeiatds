from django import forms

from .constants import TEMPOS_MINUTOS_CHOICES, valor_para_tempo_minutos
from .models import Preso

# Turmas sugeridas — pode ser removido e virar choice dinâmica no futuro.
TURMAS_SUGERIDAS = ["3º TDS", "2º TDS", "1º TDS", "3º ADM", "3º INFO"]


class PresoForm(forms.ModelForm):
    """Formulário de cadastro de um novo preso.

    O valor é calculado em JS no frontend (para preview antes de salvar) e
    também recalculado no backend no save() do model, garantindo coerência.
    """

    nome = forms.CharField(
        widget=forms.TextInput(attrs={"class": "campo", "autocomplete": "off"}),
        label="Nome do aluno",
    )
    serie = forms.CharField(
        widget=forms.TextInput(
            attrs={"class": "campo", "list": "turmas", "autocomplete": "off"}
        ),
        label="Série/turma",
        help_text="Ex.: 3º TDS",
    )
    tempo_minutos = forms.ChoiceField(
        choices=TEMPOS_MINUTOS_CHOICES,
        widget=forms.Select(attrs={"class": "campo"}),
        label="Tempo de prisão",
    )

    class Meta:
        model = Preso
        fields = ["nome", "serie", "tempo_minutos"]

    def clean_tempo_minutos(self):
        return int(self.cleaned_data["tempo_minutos"])

    def clean(self):
        cleaned = super().clean()
        # Disponibiliza o valor calculado para preview/uso na view.
        tempo = cleaned.get("tempo_minutos")
        if tempo is not None:
            cleaned["valor_calculado"] = valor_para_tempo_minutos(tempo)
        return cleaned