from django import forms
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from parks.models import Location, Park

from django_record_picker.widgets import RecordPicker


class ParkChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class ParkForm(forms.Form):
    park = ParkChoice(
        queryset=Park.objects.all(),
        widget=RecordPicker("/parks/", label="Find a park"),
        empty_label="Choose a park",
    )


def index(request):
    form = ParkForm(request.GET or None)
    park = form.cleaned_data["park"] if form.is_valid() else None
    return render(request, "parks.html", {"form": form, "park": park})


def parks(request):
    term = request.GET["q"]
    results = Park.objects.filter(Q(name__icontains=term) | Q(state__icontains=term))
    if after := request.GET.get("after"):
        results = results.filter(pk__gt=after)
    page = list(results.order_by("pk").values("id", "name")[:5])
    return JsonResponse({"choices": page[:4], "next": page[3]["id"] if len(page) > 4 else None})


class LocationForm(forms.Form):
    park = forms.ModelChoiceField(
        queryset=Location.objects.all(),
        widget=RecordPicker("/locations/", label="Find a park"),
        empty_label="Choose a park",
    )


def locations(request):
    if "q" in request.GET:
        matches = Location.objects.matching_name(request.GET["q"]).filter(parent__isnull=False)
        return JsonResponse(
            Location.objects.picker_results(term=request.GET["q"], matches=matches, after=request.GET.get("after"), limit=4)
        )
    form = LocationForm(request.GET or None)
    park = None
    if form.is_valid():
        selected = form.cleaned_data["park"]
        park = Park.objects.filter(state=selected.parent.name, name=selected.name).first() if selected.parent_id else None
    return render(request, "parks.html", {"form": form, "park": park})


urlpatterns = [path("", index), path("parks/", parks), path("locations/", locations)]
