# django-record-picker

Search a Django `ModelChoiceField` without loading every record into the page. The form renders the current selection and fetches matching choices as you type.

![Searching Django permissions by keyboard](docs/images/search.png)

```sh
uv add git+https://github.com/ArchiveBox/django-record-picker.git
```

Add `"django_record_picker"` to `INSTALLED_APPS` and render `{{ form.media }}` with your form.

```python
from django import forms
from django.contrib.auth.models import Permission
from django_record_picker.widgets import RecordPicker


class PermissionForm(forms.Form):
    permission = forms.ModelChoiceField(
        queryset=Permission.objects.all(),
        widget=RecordPicker("/permissions/", label="Find a permission"),
    )
```

Point the widget at a JSON view that searches the records available to the current user. The picker sends `q` for the search text and `after` for the next page. Return `choices` with an `id` and `name` per item and a `next` cursor when more results are available.

On a keyboard, press ↓ to focus a result and Enter to select it. On touch screens, open the native select and choose “Find a permission…”.

![Selected permission after submitting the form](docs/images/selected.png)

The [working Django form and lookup view](tests/urls.py) use `label_from_instance` to display permission names in the select. The field’s queryset validates the submitted value.
