from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import FilterForm, ReservationForm
from .models import Equipment, Reservation


@login_required
def equipment_list(request):
    equipment = Equipment.objects.order_by("name")
    now = timezone.now()
    # что занято прямо сейчас
    busy_ids = set(Reservation.objects.filter(
        confirmed=True, cancelled=False, start__lte=now, end__gt=now
    ).values_list("equipment_id", flat=True))
    for e in equipment:
        e.busy = e.pk in busy_ids
    return render(request, "booking/equipment.html", {"equipment": equipment})


@login_required
def reservation_list(request):
    # только свои брони
    items = Reservation.objects.filter(user=request.user).select_related(
        "equipment"
    ).order_by("start")
    filter_form = FilterForm(request.GET or None)
    if filter_form.is_valid():
        equipment = filter_form.cleaned_data["equipment"]
        date = filter_form.cleaned_data["date"]
        if equipment:
            items = items.filter(equipment=equipment)
        if date:
            items = items.filter(start__date=date)
    return render(request, "booking/list.html", {"items": items, "filter_form": filter_form})


@login_required
def reservation_create(request):
    form = ReservationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user  # владелец ставится на сервере
        obj.save()
        messages.success(request, "Бронирование создано.")
        return redirect("reservation_list")
    return render(request, "booking/form.html", {"form": form})


@login_required
def reservation_edit(request, pk):
    # чужая или отменённая бронь даёт 404
    item = get_object_or_404(Reservation, pk=pk, user=request.user, cancelled=False)
    form = ReservationForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Бронирование изменено.")
        return redirect("reservation_list")
    return render(request, "booking/form.html", {"form": form})


@login_required
@require_POST
def reservation_cancel(request, pk):
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    item.cancelled = True
    item.save(update_fields=["cancelled"])  # запись остаётся в истории
    messages.success(request, "Бронирование отменено.")
    return redirect("reservation_list")


@login_required
@require_POST
def reservation_delete(request, pk):
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    item.delete()
    messages.success(request, "Бронирование удалено.")
    return redirect("reservation_list")
