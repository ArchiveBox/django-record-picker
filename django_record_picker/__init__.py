"""### `django_record_picker/record_picker.html`

For a picker outside a Django form class, include the [assets](django_record_picker/templates/django_record_picker/record_picker_assets.html)
once and the [select](django_record_picker/templates/django_record_picker/record_picker.html) wherever needed.
Pass `name`, `endpoint`, `label` and `empty_label`. The browser submits the chosen ID under `name`.

### `endpoint`

Point this at a [GET view](tests/urls.py) that filters records by the user's access and the search text in `q`.
Return `choices` with `id` and `name` for each match. Return a `next` cursor for more results or `null` on
the last page.
The browser sends that cursor back as `after`.

### `django_record_picker/record_filter.html`

Use the [filter template](django_record_picker/templates/django_record_picker/record_filter.html) on an admin list filter.
Set `picker_endpoint`, `picker_label` and `parameter_name` on the filter. Provide the clear choice first and
the selected choice
second. Choosing a record reloads the list with its ID in the URL. Set `picker_inline = True` to keep the
search box visible above the dropdown.
"""
