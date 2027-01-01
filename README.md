# django-record-picker

[![Tests](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-record-picker/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔎 **Find and select Django records by typing in a searchable dropdown.**

- Search several fields at once.
- Distinguish records with the same name by their full paths.
- Select matches by keyboard or touch.
- Add search to forms, menus and admin filters.

![Searching by state returns four Colorado national parks](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/search.png)

1. **Install**

   ```sh
   uv add django-record-picker
   ```

2. **`settings.py`**

   ```python
   INSTALLED_APPS += ["django_record_picker"]
   ```

3. **`forms.py` · [Park model](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/parks/models.py) with `name` and `state`**

   ```python
   from django import forms
   from django_record_picker.widgets import RecordPicker
   from .models import Park


   class ParkChoice(forms.ModelChoiceField):
       def label_from_instance(self, obj):
           return obj.name


   class ParkForm(forms.Form):
       park = ParkChoice(
           queryset=Park.objects.all(),
           widget=RecordPicker("/parks/", label="Find a park"),
           empty_label="Choose a park",
       )
   ```

4. **`views.py` · [Search and pagination](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/urls.py)**

   ```python
   from django.db.models import Q
   from django.http import JsonResponse
   from .models import Park


   def parks(request):
       term = request.GET.get("q", "")
       matches = Park.objects.filter(Q(name__icontains=term) | Q(state__icontains=term))
       if after := request.GET.get("after"):
           matches = matches.filter(pk__gt=after)
       page = list(matches.order_by("pk").values("id", "name")[:5])
       return JsonResponse({"choices": page[:4], "next": page[3]["id"] if len(page) > 4 else None})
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

- **Access** · Limit the search and the form’s choices to the same records.
- **Trees** · [`TreeQuerySet`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/models.py) searches names and paths on SQLite and PostgreSQL. [`TreeMixin`](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/parks/models.py) keeps the selected path visible when the form reopens.

![The selected path shows Colorado and Mesa Verde after the form is submitted](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/path.png)

![Browsing all parks with More results shows the next four parks, from Capitol Reef through Rocky Mountain](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/more.png)

[Open a selected record](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/urls.py)

![Mesa Verde selected with a link to the National Park Service visitor guide](https://raw.githubusercontent.com/ArchiveBox/django-record-picker/main/docs/images/selected.png)

[Django ModelChoiceField](https://docs.djangoproject.com/en/5.2/ref/forms/fields/#modelchoicefield) · django-autocomplete-light ([PyPI](https://pypi.org/project/django-autocomplete-light/), [GitHub](https://github.com/yourlabs/django-autocomplete-light))

[ArchiveBox form widgets](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/core/widgets.py) · [Admin filters](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/core/admin_snapshots.py)

## API Reference

[`django_record_picker/record_picker.html`](#django_record_pickerrecord_pickerhtml) · [`endpoint`](#endpoint) · [`django_record_picker/record_filter.html`](#django_record_pickerrecord_filterhtml) · [`TreeMixin`](#treemixin) · [`TreeQuerySet`](#treequeryset) · [`RecordPicker`](#recordpicker)

### `django_record_picker/record_picker.html`

For a picker outside a Django form class, include the [assets](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/templates/django_record_picker/record_picker_assets.html)
once and the [select](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/templates/django_record_picker/record_picker.html) wherever needed.
Pass `name`, `endpoint`, `label` and `empty_label`. The browser submits the chosen ID under `name`.

### `endpoint`

Point this at a [GET view](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/urls.py) that filters records by the user's access and the search text in `q`.
Return `choices` with `id` and `name` for each match. Return a `next` cursor for more results or `null` on
the last page.
The browser sends that cursor back as `after`.

### `django_record_picker/record_filter.html`

Use the [filter template](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/templates/django_record_picker/record_filter.html) on an admin list filter.
Set `picker_endpoint`, `picker_label` and `parameter_name` on the filter. Provide the clear choice first and
the selected choice
second. Choosing a record reloads the list with its ID in the URL. Set `picker_inline = True` to keep the
search box visible above the dropdown.

### `TreeMixin`

[`from django_record_picker.models import TreeMixin`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/models.py#L8)

```python
class TreeMixin:
    def has_cycle(self): ...

    @classmethod
    def ordered_tree(cls, records=None, *, path_pattern=None, granted=None): ...

    @classmethod
    def path_choices(cls, records=None): ...

    @classmethod
    def ancestor_map(cls, records, *, visible=None): ...

    def path_parts(self, by_id): ...

    @classmethod
    def picker_choices(cls, records, *, visible=None): ...

    @classmethod
    def subtree_ids(cls, pk): ...
```

Add this mixin to a model with `name`, `position` and a `parent` foreign key to itself.

When the form uses primary keys, [`RecordPicker`](#recordpicker) reads the selected record and its visible ancestors to display
a path. Use [`TreeMixin.ordered_tree`](#treemixinordered_tree) to show the same hierarchy outside the picker.

#### `TreeMixin.ordered_tree`

```python
@classmethod
def ordered_tree(cls, records=None, *, path_pattern=None, granted=None): ...
```

Call when building a tree view. Pass records the user can see, or omit `records` to load the whole tree.

The returned list places parents before children. Each instance gets `level`, `path_label` and `has_children`
for rendering. These attributes live only in memory.

#### `TreeMixin.path_choices`

```python
@classmethod
def path_choices(cls, records=None): ...
```

Return `(id, path_label)` pairs for a Django choice field.

Pass a filtered list from [`ordered_tree`](#treemixinordered_tree) to keep parent names in the labels even when only children are selectable.

### `TreeQuerySet`

[`from django_record_picker.models import TreeQuerySet`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/models.py#L110)

```python
class TreeQuerySet(models.QuerySet):
    def matching_name(self, term): ...

    def picker_page(self, *, limit, term="", matches=None, after=None, exclude=None): ...

    def picker_results(self, *, term, matches, after="", exclude=None, destination=False, limit=20): ...
```

Set `objects = TreeQuerySet.as_manager()` on a tree model with `id`, `parent`, `position` and `name` fields.

In the search view, restrict the queryset to visible rows, then call [`TreeQuerySet.picker_results`](#treequerysetpicker_results) to build a
page of choices
with their parent names. The search reads the tree on SQLite or PostgreSQL.

#### `TreeQuerySet.picker_page`

```python
def picker_page(self, *, limit, term="", matches=None, after=None, exclude=None): ...
```

Return up to `limit` choices in tree order. Pass the previous page’s last record ID as `after`.

Supply a filtered queryset as `matches` to choose the results while keeping visible parent names in each path.

#### `TreeQuerySet.picker_results`

```python
def picker_results(self, *, term, matches, after="", exclude=None, destination=False, limit=20): ...
```

Build a JSON payload for [`RecordPicker`](#recordpicker) from the current search term and the records matching it.

Pass `matches` filtered by the search and permissions, for example with `queryset.matching_name(term)` on the
visible
queryset. The browser sends the signed `next` cursor back as `after`. An empty cursor marks the last page.

For a [location tree](https://github.com/ArchiveBox/django-record-picker/blob/main/tests/parks/models.py), offer parks as choices and keep their state names in the labels.

```python
def locations(request):
    term = request.GET.get("q", "")
    places = Location.objects.all()
    parks = places.matching_name(term).filter(parent__isnull=False)
    return JsonResponse(
        places.picker_results(
            term=term,
            matches=parks,
            after=request.GET.get("after", ""),
            limit=4,
        )
    )
```

### `RecordPicker`

[`from django_record_picker.widgets import RecordPicker`](https://github.com/ArchiveBox/django-record-picker/blob/main/django_record_picker/widgets.py#L10)

```python
class RecordPicker(forms.Select):
    def __init__(self, endpoint, *, label=None, attrs=None): ...

    def optgroups(self, name, value, attrs=None): ...
```

Use this widget on a `ModelChoiceField` to load only the current selection when Django renders the form.

As the user types, the browser sends `q` and a page cursor `after` to `endpoint`. Return JSON with `choices`
and `next`.
Selecting a result updates the form field. Django checks its value against the field's queryset on submit.
