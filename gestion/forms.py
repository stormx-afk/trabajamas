from django import forms

from .models import Encuesta

ESCALA = [(5, "😄 Muy bien"), (4, "🙂 Bien"), (3, "😐 Regular"), (2, "🙁 Mal"), (1, "😞 Muy mal")]
ESCALA_FACIL = [(5, "Muy fácil"), (4, "Fácil"), (3, "Normal"), (2, "Difícil"), (1, "Muy difícil")]


class EncuestaForm(forms.ModelForm):
    satisfaccion = forms.TypedChoiceField(label="¿Qué tan satisfecho(a) estás con TRABAJA +?", choices=ESCALA,
                                          coerce=int, widget=forms.RadioSelect(attrs={"class": "caritas"}))
    facilidad = forms.TypedChoiceField(label="¿Qué tan fácil fue usar la plataforma?", choices=ESCALA_FACIL,
                                       coerce=int, widget=forms.RadioSelect)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["recomendaria"].choices = Encuesta.Recomendaria.choices  # sin la opción vacía

    class Meta:
        model = Encuesta
        fields = ["satisfaccion", "facilidad", "recomendaria", "comentario"]
        widgets = {"recomendaria": forms.RadioSelect,
                   "comentario": forms.Textarea(attrs={"rows": 3, "maxlength": 500,
                                                       "placeholder": "Opcional: cuéntanos qué te gustó o qué cambiarías."})}
