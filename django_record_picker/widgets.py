from typing import ClassVar

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class RecordPicker(forms.Select):
    """Render the current record only. The browser requests choices on demand."""

    class Media:
        css: ClassVar = {"all": ["django_record_picker/record-picker.css"]}
        js: ClassVar = ["django_record_picker/record-picker.js"]

    def __init__(self, endpoint, *, label=None, attrs=None):
        super().__init__({"data-picker": endpoint, "data-picker-label": label or _("Find a record"), **(attrs or {})})

    def selected_choices(self, iterator, queryset):
        # Hierarchical labels can require a single lookup across all visible ancestors.
        return (iterator.choice(item) for item in queryset)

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
            choices.extend(self.selected_choices(iterator, iterator.queryset.filter(**{f"{field}__in": selected})))
        except (ValidationError, ValueError):
            pass  # The bound field displays the invalid-choice error.
        widget = forms.Select(choices=choices)
        return widget.optgroups(name, value, attrs)
