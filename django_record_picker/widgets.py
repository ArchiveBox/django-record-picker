from typing import ClassVar

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .models import TreeMixin


class RecordPicker(forms.Select):
    """Use this widget on a `ModelChoiceField` to load only the current selection when Django renders the form.

    As the user types, the browser sends `q` and a page cursor `after` to `endpoint`. Return JSON with `choices`
    and `next`.
    Selecting a result updates the form field. Django checks its value against the field's queryset on submit.
    """

    class Media:
        css: ClassVar = {"all": ["django_record_picker/record-picker.css"]}
        js: ClassVar = ["django_record_picker/record-picker.js"]

    def __init__(self, endpoint, *, label=None, attrs=None):
        super().__init__({"data-picker": endpoint, "data-picker-label": label or _("Find a record"), **(attrs or {})})

    def optgroups(self, name, value, attrs=None):
        choices = []
        iterator = self.choices
        if iterator.field.empty_label is not None:
            choices.append(("", iterator.field.empty_label))
        try:
            # Use the field's own queryset and labels so off-page selections
            # cannot expand its visibility or bypass to_field_name.
            field = iterator.field.to_field_name or "pk"
            selected = [item for item in value if item]
            queryset = iterator.queryset.filter(**{f"{field}__in": selected})
            # Tree results are keyed by primary key. A custom field may use
            # another identifier and must keep Django's own choice values.
            if issubclass(queryset.model, TreeMixin) and field in ("pk", queryset.model._meta.pk.name):
                records = queryset.model.picker_choices(queryset, visible=iterator.queryset)
                choices.extend((item["id"], item["name"]) for item in records)
            else:
                choices.extend(iterator.choice(item) for item in queryset)
        except (ValidationError, ValueError):
            pass  # The bound field displays the invalid-choice error.
        widget = forms.Select(choices=choices)
        return widget.optgroups(name, value, attrs)
