from copy import copy

from django.core import signing
from django.db import connections, models
from django.db.models import Q


class TreeMixin:
    """Add this mixin to a model with `name`, `position` and a `parent` foreign key to itself.

    When the form uses primary keys, `RecordPicker` reads the selected record and its visible ancestors to display
    a path. Use `TreeMixin.ordered_tree` to show the same hierarchy outside the picker.
    """

    def has_cycle(self):
        parent_id = self.parent_id
        seen = {self.pk} if self.pk is not None else set()
        while parent_id is not None:
            if parent_id in seen:
                return True
            seen.add(parent_id)
            parent_id = type(self).objects.filter(pk=parent_id).values_list("parent_id", flat=True).first()
        return False

    @classmethod
    def ordered_tree(cls, records=None, *, path_pattern=None, granted=None):
        """Call when building a tree view. Pass records the user can see, or omit `records` to load the whole tree.

        The returned list places parents before children. Each instance gets `level`, `path_label` and `has_children`
        for rendering. These attributes live only in memory.
        """
        if records is None:
            records = cls.objects.order_by()
        by_id = {item.pk: item for item in records}
        children, shared_roots = {}, {}
        for item in by_id.values():
            # A direct grant can start below a hidden ancestor. Keep it as a
            # candidate root until we know whether a visible path reaches it.
            if item.parent_id is not None and (
                item.parent_id not in by_id if granted is None else item.pk in granted and item.parent_id not in granted
            ):
                shared_roots[item.pk] = item
            children.setdefault(item.parent_id, []).append(item)
        for siblings in children.values():
            siblings.sort(key=lambda f: (f.position, f.name, str(f.pk)))
        ordered = []
        pending = [(item, 0) for item in reversed(children.get(None, []))]
        while pending or shared_roots:
            if pending:
                item, level = pending.pop()
                shared_roots.pop(item.pk, None)
            else:
                # Hide the parent ID in sidebar markup and breadcrumbs without
                # changing the real relationship on the caller’s object.
                pk, root = shared_roots.popitem()
                item = by_id[pk] = copy(root)
                item.parent_id = None
                level = 0
            item.level = level
            item.path_label = f"{by_id[item.parent_id].path_label} / {item.name}" if item.parent_id is not None else item.name
            if path_pattern is None or path_pattern.search(item.path_label):
                ordered.append(item)
            pending.extend((child, level + 1) for child in reversed(children.get(item.pk, [])))
        for item in ordered:
            item.has_children = bool(children.get(item.pk))
        return ordered

    @classmethod
    def path_choices(cls, records=None):
        """Return `(id, path_label)` pairs for a Django choice field.

        Pass a filtered list from `ordered_tree` to keep parent names in the labels even when only children are selectable.
        """
        return [(item.pk, item.path_label) for item in (cls.ordered_tree() if records is None else records)]

    @classmethod
    def ancestor_map(cls, records, *, visible=None):
        by_id = {item.pk: item for item in records}
        pending = {item.parent_id for item in by_id.values() if item.parent_id is not None} - by_id.keys()
        while pending:
            ancestors = (visible if visible is not None else cls.objects).only("name", "parent").in_bulk(pending)
            by_id.update(ancestors)
            pending = {item.parent_id for item in ancestors.values() if item.parent_id is not None} - by_id.keys()
        return by_id

    def path_parts(self, by_id):
        path, seen, item = [], set(), self
        while item and item.pk not in seen:
            seen.add(item.pk)
            path.append(item.name)
            item = by_id.get(item.parent_id)
        return list(reversed(path))

    @classmethod
    def picker_choices(cls, records, *, visible=None):
        records = list(records)
        by_id = cls.ancestor_map(records, visible=visible)
        return [{"id": str(item.pk), "name": " / ".join(item.path_parts(by_id))} for item in records]

    @classmethod
    def subtree_ids(cls, pk):
        pending = {cls._meta.pk.to_python(pk)}
        result = set()
        while pending:
            result.update(pending)
            pending = set(cls.objects.filter(parent_id__in=pending).values_list("pk", flat=True)) - result
        return result


class TreeQuerySet(models.QuerySet):
    """Set `objects = TreeQuerySet.as_manager()` on a tree model with `id`, `parent`, `position` and `name` fields.

    In the search view, restrict the queryset to visible rows, then call `TreeQuerySet.picker_results` to build a
    page of choices
    with their parent names. The search reads the tree on SQLite or PostgreSQL.
    """

    def matching_name(self, term):
        if not term:
            return self
        matches = Q(name__icontains=term)
        parts = term.split(" / ")
        if len(parts) > 1 and all(parts):
            path = Q()
            for depth, part in enumerate(reversed(parts)):
                prefix = "parent__" * depth
                path &= Q(**{f"{prefix}name__icontains": part})
                if depth and self.query.where:
                    path &= Q(**{f"{prefix}pk__in": self.order_by().values("pk")})
            matches |= path
        return self.filter(matches)

    def picker_page(self, *, limit, term="", matches=None, after=None, exclude=None):
        """Return up to `limit` choices in tree order. Pass the previous page’s last record ID as `after`.

        Supply a filtered queryset as `matches` to choose the results while keeping visible parent names in each path.
        """
        db = connections[self.db]
        table = db.ops.quote_name(self.model._meta.db_table)
        # Keep membership (including destination eligibility) in the ORM. The
        # recursive part has no Django equivalent and is shared by SQLite/Postgres.
        candidates = matches if matches is not None else self.matching_name(term)
        matches, params = candidates.order_by().values("pk").query.get_compiler(using=self.db).as_sql()
        params = list(params)
        # The original queryset defines visibility. Search and destination
        # filters can omit a readable parent without hiding its breadcrumb.
        parent_filter = ""
        if self.query.where:
            visible, bindings = self.order_by().values("pk").query.get_compiler(using=self.db).as_sql()
            parent_filter = f"AND f.parent_id IN ({visible})"
            params.extend(bindings)
        excluded = ""
        if exclude:
            excluded = "WHERE f.id <> %s"
            params.append(self.model._meta.pk.get_db_prep_value(exclude, db))
        # The key is an encoded sequence, even when names use a locale with
        # numeric collation. Compare its bytes consistently for sort and seek.
        collation = '"C"' if db.vendor == "postgresql" else "BINARY"
        sort_key = f"tree.sort_key COLLATE {collation}"
        continuation = ""
        if after:
            continuation = f"WHERE {sort_key} > (SELECT sort_key FROM tree WHERE id = %s)"
            params.append(self.model._meta.pk.get_db_prep_value(after, db))
        # Rank siblings within each branch. Fixed-width numeric components make
        # a parent's key a prefix of every descendant's key, even at page breaks.
        # Ascend from matches first so a rare search only sorts its own branches.
        # Rank all visible roots together, including children of hidden parents,
        # so different grants never reuse a cursor position.
        sql = f"""
            WITH RECURSIVE matches(id) AS ({matches}),
            ancestors(id) AS (
                SELECT id FROM matches
                UNION
                SELECT f.parent_id FROM {table} f JOIN ancestors a ON f.id = a.id
                WHERE f.parent_id IS NOT NULL {parent_filter}
            ),
            siblings AS (
                SELECT f.id, parent.id AS parent_id, f.name,
                       CAST(1000000000000000000 + ROW_NUMBER() OVER (
                           PARTITION BY parent.id ORDER BY f.position, f.name COLLATE {collation}, f.id
                       ) AS TEXT) AS step
                FROM {table} f JOIN ancestors a ON a.id = f.id
                LEFT JOIN ancestors parent ON parent.id = f.parent_id {excluded}
            ),
            tree(id, label, sort_key) AS (
                SELECT id, CAST(name AS TEXT), step FROM siblings WHERE parent_id IS NULL
                UNION ALL
                SELECT s.id, t.label || ' / ' || s.name, t.sort_key || s.step
                FROM tree t JOIN siblings s ON s.parent_id = t.id
            )
            SELECT tree.id, tree.label FROM tree JOIN matches ON matches.id = tree.id
            {continuation} ORDER BY {sort_key} LIMIT %s
        """
        with db.cursor() as cursor:
            cursor.execute(sql, [*params, limit])
            return [{"id": str(self.model._meta.pk.to_python(pk)), "name": name} for pk, name in cursor.fetchall()]

    def picker_results(self, *, term, matches, after="", exclude=None, destination=False, limit=20):
        """Build a JSON payload for `RecordPicker` from the current search term and the records matching it.

        Pass `matches` filtered by the search and permissions, for example with `queryset.matching_name(term)` on the
        visible
        queryset. The browser sends the signed `next` cursor back as `after`. An empty cursor marks the last page.

        For a [location tree](tests/parks/models.py), offer parks as choices and keep their state names in the labels.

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
        """
        scope = [term, destination, str(exclude or "")]
        salt = "folder-autocomplete-tree"
        last = None
        if after:
            cursor = signing.loads(after, salt=salt)
            if cursor[:3] != scope:
                raise ValueError("Invalid cursor")
            last = self.model._meta.pk.to_python(cursor[3])
        page = self.picker_page(limit=limit + 1, matches=matches, after=last, exclude=exclude)
        return {
            "choices": page[:limit],
            "next": signing.dumps([*scope, page[limit - 1]["id"]], salt=salt) if len(page) > limit else "",
        }
