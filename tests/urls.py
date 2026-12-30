from django import forms
from django.contrib.auth.models import Permission
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path

from django_record_picker.widgets import RecordPicker


class PermissionChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class PermissionForm(forms.Form):
    permission = PermissionChoice(
        queryset=Permission.objects.select_related("content_type"),
        widget=RecordPicker("/permissions/", label="Find a permission"),
        empty_label="Choose a permission",
    )


def index(request):
    form = PermissionForm(request.GET or None)
    permission = form.cleaned_data["permission"] if form.is_valid() else None
    return render(request, "permissions.html", {"form": form, "permission": permission})


def permissions(request):
    results = Permission.objects.filter(name__icontains=request.GET["q"])
    if after := request.GET.get("after"):
        results = results.filter(pk__gt=after)
    page = list(results.order_by("pk").values("id", "name")[:5])
    return JsonResponse({"choices": page[:4], "next": page[3]["id"] if len(page) > 4 else None})


urlpatterns = [path("", index), path("permissions/", permissions)]
