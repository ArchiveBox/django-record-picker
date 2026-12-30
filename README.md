# django-record-picker

[![Tests](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔎 Add a searchable dropdown to a Django form. For large tables, `RecordPicker` keeps the initial page small by loading only the saved selection. It fetches matching records a page at a time as people search.

![Searching by state returns four Colorado national parks](docs/images/search.png)

1. **Install**

   ```sh
   uv add git+https://github.com/ArchiveBox/django-record-picker.git
   ```

2. **`settings.py`**

   ```python
   INSTALLED_APPS += ["django_record_picker"]
   ```

3. **`forms.py` · Model with a `name` field**

   ```python
   from django import forms
   from django_record_picker.widgets import RecordPicker
   from .models import Park


   class ParkForm(forms.Form):
       park = forms.ModelChoiceField(queryset=Park.objects.all(), widget=RecordPicker("/parks/"))
   ```

4. **`views.py` · [Search and pagination](tests/urls.py)**

   ```python
   from django.http import JsonResponse
   from .models import Park


   def parks(request):
       matches = Park.objects.filter(name__icontains=request.GET.get("q", ""))
       if after := request.GET.get("after"):
           matches = matches.filter(pk__gt=after)
       page = list(matches.order_by("pk").values("id", "name")[:21])
       return JsonResponse({"choices": page[:20], "next": page[19]["id"] if len(page) > 20 else None})
   ```

5. **`urls.py`**

   ```python
   from django.urls import path
   from .views import parks

   urlpatterns = [path("parks/", parks)]
   ```

6. **[Form template](tests/templates/parks.html)**

   ```django
   {{ form.media }}
   {{ form.as_p }}
   ```

```mermaid
flowchart LR
    A["Type a search"] -->|q and after| B["Your Django view"]
    B -->|choices and next| C["Matching records"]
    C -->|Choose| D["Selected record ID"]
```

- **Search** sends the text as `q`. Each result needs an `id` and a `name`.
- **More results** sends the previous page’s `next` value as `after`.
- **Access** depends on both queries. Restrict the search results and the form field to the same records. Django checks the submitted ID against the field’s queryset.

![Browsing all parks with More results shows the next four parks, from Capitol Reef through Rocky Mountain](docs/images/more.png)

Press ↓ to focus a result and Enter to select it. On touch screens, the native dropdown includes a search option.

![Mesa Verde selected with a link to the National Park Service visitor guide](docs/images/selected.png)

[Django ModelChoiceField](https://docs.djangoproject.com/en/5.2/ref/forms/fields/#modelchoicefield) · [ArchiveBox folder picker](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/core/widgets.py) · [Folder lookup](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/api/v1_folders.py) · django-autocomplete-light ([PyPI](https://pypi.org/project/django-autocomplete-light/), [GitHub](https://github.com/yourlabs/django-autocomplete-light))
