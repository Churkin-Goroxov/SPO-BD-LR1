from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

BUSY_MESSAGE = "Выбранное оборудование уже забронировано на указанный период. Выберите другое время."


class Equipment(models.Model):
    name = models.CharField("Название", max_length=120)
    inventory_number = models.CharField("Инвентарный номер", max_length=30, unique=True)
    is_active = models.BooleanField("Активно", default=True)

    def __str__(self):
        return f"{self.name} ({self.inventory_number})"


class Reservation(models.Model):
    equipment = models.ForeignKey(
        Equipment, on_delete=models.PROTECT,
        related_name="reservations", verbose_name="Оборудование"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE
    )
    start = models.DateTimeField("Начало")
    end = models.DateTimeField("Конец")
    confirmed = models.BooleanField(default=True)
    cancelled = models.BooleanField("Отменено", default=False)  # шаг 9, задание 1
    purpose = models.CharField("Цель", max_length=255)  # на шаге 3 меняем 200 на 255

    def clean(self):
        super().clean()
        if self.start and self.end and self.start >= self.end:
            raise ValidationError({"end": "Конец должен быть позже начала."})
        # отменённые брони никому не мешают
        if self.equipment_id and self.confirmed and not self.cancelled:
            if not self.equipment.is_active:
                raise ValidationError("Нельзя бронировать неактивное оборудование.")
            if self.start and self.end:
                conflicts = Reservation.objects.filter(
                    equipment_id=self.equipment_id, confirmed=True, cancelled=False,
                    start__lt=self.end, end__gt=self.start
                )
                if self.pk:
                    conflicts = conflicts.exclude(pk=self.pk)
                if conflicts.exists():
                    raise ValidationError(BUSY_MESSAGE)

    def __str__(self):
        return f"{self.equipment} / {self.start} - {self.end}"
