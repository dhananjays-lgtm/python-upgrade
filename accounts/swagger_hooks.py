"""
accounts/swagger_hooks.py

Preprocessing hook for drf-spectacular.
Filters the schema to only include endpoints that have explicit @extend_schema
tags — keeps the Swagger UI clean by excluding legacy admin views.
"""

# Known tags defined in our @extend_schema decorators
DOCUMENTED_TAGS = {
    "Auth", "OTP Login", "Timeline", "Activity",
    "Profile", "League", "Social", "Rewards", "Tambola", "Cricket",
}


def _extract_tags_from_schema_cls(schema_cls):
    """
    drf-spectacular's ExtendedSchema stores tags in a closure inside get_tags().
    We call get_tags() with a mock self that passes is_in_scope() check.
    """
    if schema_cls is None:
        return []
    try:
        # Create a minimal mock that satisfies is_in_scope()
        class MockSelf:
            view = None
            method = 'POST'

        instance = MockSelf()
        # Bind get_tags to our mock instance
        tags = schema_cls.get_tags(instance)
        return tags or []
    except Exception:
        pass

    # Fallback: inspect the closure variables of get_tags
    try:
        import inspect
        closure = schema_cls.get_tags.__closure__
        if closure:
            for cell in closure:
                try:
                    val = cell.cell_contents
                    if isinstance(val, (list, tuple)) and val and isinstance(val[0], str):
                        return list(val)
                except ValueError:
                    pass
    except Exception:
        pass

    return []


def filter_tagged_endpoints(endpoints, **kwargs):
    """
    Only include endpoints whose view has @extend_schema with one of our tags.
    Endpoints without @extend_schema (legacy admin views) are excluded.
    """
    filtered = []
    for path, path_regex, method, callback in endpoints:
        view_cls = getattr(callback, 'cls', None)
        if view_cls is None:
            continue

        has_tag = False
        for http_method in ('get', 'post', 'put', 'patch', 'delete'):
            handler = getattr(view_cls, http_method, None)
            if handler is None:
                continue

            schema_cls = getattr(handler, 'kwargs', {}).get('schema')
            if schema_cls is None:
                continue

            tags = _extract_tags_from_schema_cls(schema_cls)
            if any(t in DOCUMENTED_TAGS for t in tags):
                has_tag = True
                break

        if has_tag:
            filtered.append((path, path_regex, method, callback))

    return filtered
