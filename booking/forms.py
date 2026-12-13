from django import forms
from .models import Equipment, Reservation

DT_FORMAT = "%Y-%m-%dT%H:%M"


class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ("equipment", "start", "end", "purpose")
        widgets = {
            "start": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DT_FORMAT),
            "end": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DT_FORMAT),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # классы tabler для полей
        for name, field in self.fields.items():
            field.widget.attrs["class"] = "form-select" if name == "equipment" else "form-control"


# форма фильтра списка (GET)
class FilterForm(forms.Form):
    equipment = forms.ModelChoiceField(
        queryset=Equipment.objects.all(), required=False,
        label="Оборудование", empty_label="Все",
        widget=forms.Select(attrs={"class": "form-select"})
    )
    date = forms.DateField(
        required=False, label="Дата начала",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d")
    )
