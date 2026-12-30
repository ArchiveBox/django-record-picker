# django-record-picker

[![Tests](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔎 Which permission lets a colleague edit user accounts? Type `user` to narrow the list to four actions, then choose **Can change user**.

Django, a Python web framework, usually builds a dropdown by putting every choice in the page. That works well for a short list. With thousands of database records, the browser has to download them all before you can choose one. This picker starts with the saved selection and asks the server for a page of matches as you type.

![Searching Django permissions by keyboard](docs/images/search.png)

```sh
uv add git+https://github.com/ArchiveBox/django-record-picker.git
```

```mermaid
flowchart LR
    A["Type a search"] -->|q and after| B["Your Django view"]
    B -->|choices and next| C["Matching records"]
    C -->|Choose| D["Form field ID"]
```

In your project’s `settings.py`, add `"django_record_picker"` to `INSTALLED_APPS`. Django’s `ModelChoiceField` accepts one database record. Its `queryset` defines the available records and its widget displays the control. This example uses Django’s built-in permissions.

```python
from django import forms
from django.contrib.auth.models import Permission
from django_record_picker.widgets import RecordPicker


class PermissionChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class PermissionForm(forms.Form):
    permission = PermissionChoice(
        queryset=Permission.objects.all(),
        widget=RecordPicker("/permissions/", label="Find a permission"),
        empty_label="Choose a permission",
    )
```

Pass `PermissionForm()` to your [template](tests/templates/permissions.html) as `form`. Include `{{ form.media }}` to load the styles and scripts and `{{ form.permission }}` to show the picker.

The [example server](tests/urls.py) reads the search text from `q` at `/permissions/`. It returns JSON with four `choices`, each with an `id` and a `name`. If more matches exist, it sets `next` to the last ID shown. **More results** sends that ID back as `after` to fetch the following page.

![The next page lists the four permissions for managing groups](docs/images/more.png)

On a keyboard, press ↓ to focus a result and Enter to select it. On touch screens, open the native select and choose “Find a permission…”.

![Selected permission after submitting the form](docs/images/selected.png)

The form submits the selected ID. Restrict both the lookup and the form’s queryset to records the current user may choose, since Django checks the submitted ID against that queryset.

[Django’s field reference](https://docs.djangoproject.com/en/5.2/ref/forms/fields/#modelchoicefield) explains this check, and [django-autocomplete-light on PyPI](https://pypi.org/project/django-autocomplete-light/) ([GitHub](https://github.com/yourlabs/django-autocomplete-light)) offers another approach to searching related records. For a folder tree, see how ArchiveBox pairs its [folder picker](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/core/widgets.py) with a [lookup that returns full paths](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/api/v1_folders.py).
