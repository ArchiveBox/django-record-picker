from django.core import signing
from django.db import connections, models
from django.db.models import Q


class TreeQuerySet(models.QuerySet):
    """Search paths on a tree with id, parent, position and name columns."""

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
        """Return matching IDs and breadcrumbs in sidebar order, including across pages."""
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
        """Keep signed page positions specific to the search and allowed destinations."""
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
