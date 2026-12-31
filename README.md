# django-record-picker

[![Tests](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔎 Add a searchable dropdown to a Django form. For large tables, `RecordPicker` keeps the initial page small by loading only the saved selection. It fetches matching records a page at a time as people search.

![Searching by state returns four Colorado national parks](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/search.png)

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

4. **`views.py` · [Search and pagination](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/urls.py)**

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

6. **[Form template](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/templates/parks.html)**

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
- **Trees** · [`TreeQuerySet`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/models.py) searches paths on SQLite and PostgreSQL. [`TreeMixin`](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/parks/models.py) orders children under their parents and includes visible ancestors in the selected label.
- **Access** depends on both queries. Restrict the search results and the form field to the same records. Django checks the submitted ID against the field’s queryset.

![The selected path shows Colorado and Mesa Verde after the form is submitted](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/path.png)

![Browsing all parks with More results shows the next four parks, from Capitol Reef through Rocky Mountain](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/more.png)

Press ↓ to focus a result and Enter to select it. On touch screens, the native dropdown includes a search option.

![Mesa Verde selected with a link to the National Park Service visitor guide](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/selected.png)

[Django ModelChoiceField](https://docs.djangoproject.com/en/5.2/ref/forms/fields/#modelchoicefield) · django-autocomplete-light ([PyPI](https://pypi.org/project/django-autocomplete-light/), [GitHub](https://github.com/yourlabs/django-autocomplete-light))

## API Reference

[`django_record_picker/record_picker.html`](#django_record_pickerrecord_pickerhtml) · [`endpoint`](#endpoint) · [`django_record_picker/record_filter.html`](#django_record_pickerrecord_filterhtml) · [`TreeMixin`](#treemixin) · [`TreeQuerySet`](#treequeryset) · [`RecordPicker`](#recordpicker)

### `django_record_picker/record_picker.html`

For a picker outside a Django form class, include the [assets](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/templates/django_record_picker/record_picker_assets.html)
once and the [select](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/templates/django_record_picker/record_picker.html) wherever needed.
Pass `name`, `endpoint`, `label` and `empty_label`. The browser submits the chosen ID under `name`.

### `endpoint`

Point this at a [GET view](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/urls.py) that filters records by the user's access and the search text in `q`.
Return `choices` with `id` and `name` for each match. Return a `next` cursor for more results or `null` on the last page.
The browser sends that cursor back as `after`.

### `django_record_picker/record_filter.html`

Use the [filter template](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/templates/django_record_picker/record_filter.html) on an admin list filter.
Set `picker_endpoint`, `picker_label` and `parameter_name` on the filter. Provide the clear choice first and the selected choice
second. Choosing a record reloads the list with its ID in the URL.

### `TreeMixin`

[`from django_record_picker.models import TreeMixin`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/models.py#L8)

Add this mixin to a model with `name`, `position` and a `parent` foreign key to itself.

When the form uses primary keys, [`RecordPicker`](#recordpicker) reads the selected record and its visible ancestors to display
a path. Use [`TreeMixin.ordered_tree`](#treemixinordered_tree) to show the same hierarchy outside the picker.

#### `TreeMixin.ordered_tree`

Call when building a tree view. Pass records the user can see, or omit `records` to load the whole tree.

The returned list places parents before children. Each instance gets `level`, `path_label` and `has_children`
for rendering. These attributes live only in memory.

`ordered_tree(records=None, *, path_pattern=None, granted=None)`

### `TreeQuerySet`

[`from django_record_picker.models import TreeQuerySet`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/models.py#L109)

Set `objects = TreeQuerySet.as_manager()` on a tree model with `id`, `parent`, `position` and `name` fields.

In your search view, restrict the queryset to visible rows, then call [`TreeQuerySet.picker_results`](#treequerysetpicker_results) to build a page of choices
with their parent names. The search reads the tree on SQLite or PostgreSQL.

#### `TreeQuerySet.picker_results`

Build a JSON payload for [`RecordPicker`](#recordpicker) from the current search term and the records matching it.

Pass `matches` filtered by the search and permissions, for example with `queryset.matching_name(term)` on the visible
queryset. The browser sends the signed `next` cursor back as `after`. An empty cursor marks the last page.

```python
picker_results(
    *, term, matches, after='', exclude=None, destination=False, limit=20,
)
```

### `RecordPicker`

[`from django_record_picker.widgets import RecordPicker`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/widgets.py#L10)

Use this widget on a `ModelChoiceField` to load only the current selection when Django renders the form.

As the user types, the browser sends `q` and a page cursor `after` to `endpoint`. Return JSON with `choices` and `next`.
Selecting a result updates the form field. Django checks its value against the field's queryset on submit.

`RecordPicker(endpoint, *, label=None, attrs=None)`
