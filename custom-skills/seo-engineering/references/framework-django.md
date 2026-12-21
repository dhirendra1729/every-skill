# Framework Playbook: Django / Server Monoliths

Load when `fingerprint_repo.py` detects `manage.py`, `requirements.txt` with
`Django`, or `settings.py` with Django apps.

## Fingerprint Signals

- `manage.py`, `<project>/settings.py`, `templates/` with `base.html`.
- `INSTALLED_APPS` containing `django.contrib.sitemaps`, `wagtail`, `mezzanine`,
  or a CMS.
- `requirements.txt` / `pyproject.toml` for version and SEO packages.

## Rendering Model in One Paragraph

Django renders complete HTML per request; crawlers get everything. The failures
are inheritance failures (one static title for the whole site), canonical and
redirect misconfiguration behind proxies, sitemap querysets leaking drafts, and
ORM N+1 queries inflating TTFB into a CWV problem.

## Trap Table

### T1. Static `<title>` inherited from `base.html`

**Symptom:** every page ships the base template's title; Search Console shows
duplicate titles sitewide.

**Fix:** make the head a block system with per-view context:

```django
{# templates/base.html #}
<title>{% block title %}{{ site_name }}{% endblock %}</title>
{% block canonical %}{% endblock %}
```

```django
{# templates/blog/post_detail.html #}
{% block title %}{{ post.title }} | {{ site_name }}{% endblock %}
{% block canonical %}<link rel="canonical" href="{{ post.get_absolute_url_full }}">{% endblock %}
```

### T2. Relative or parameter-polluted canonicals

**Symptom:** canonicals that are relative paths, or that keep tracking parameters
(`?utm_*`, `?gclid`, `?ref`), so every campaign URL is a separate canonical.

**Fix:** an explicit escaped canonical block built from the request path with
non-canonical query parameters stripped:

```python
# context processor or template tag
TRACKING_PARAMS = {'utm_source','utm_medium','utm_campaign','utm_term','utm_content','gclid','fbclid','ref'}

def canonical_url(request):
    params = {k: v for k, v in request.GET.items() if k not in TRACKING_PARAMS}
    query = urlencode(params)
    return f"https://www.example.com{request.path}{'?' + query if query else ''}"
```

### T3. Proxy HTTPS redirect loops

**Symptom:** behind a load balancer terminating TLS, `SECURE_SSL_REDIRECT = True`
redirect-loops because Django sees every request as HTTP.

**Fix:** set the proxy header BEFORE enabling the redirect:

```python
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
```

Verify with `curl -sI http://...` expecting exactly one 301 to HTTPS.

### T4. `APPEND_SLASH` mismatches

**Symptom:** extra redirect hops on slash variants, or POST runtime errors when
`APPEND_SLASH` tries to redirect a POST.

**Fix:** keep `APPEND_SLASH = True` with a consistent URL convention (trailing
slash everywhere in `urls.py` and templates). Never hand-write slashless internal
links; use `{% url %}`.

### T5. Sitemap listing drafts or refreshing `updated_at`

**Symptoms:** `django.contrib.sitemaps` exposing unpublished rows; a view counter
calling `.save()` on every view, refreshing `updated_at` and poisoning `lastmod`.

**Fix:**

```python
class PostSitemap(Sitemap):
    def queryset(self):
        return Post.objects.published()  # never drafts

    def lastmod(self, obj):
        return obj.published_at or obj.content_edited_at  # not auto_now
```

Increment counters with `F()` expressions and `update()`, never `.save()` on the
content model:

```python
Post.objects.filter(pk=post.pk).update(views=F('views') + 1)
```

### T6. N+1 ORM queries inflating TTFB

**Symptom:** list pages run one query per row for authors/categories; TTFB climbs
past the LCP budget on real connections.

**Detect:** Django Debug Toolbar or `connection.queries` in a test; count queries
per list view.

**Fix:** `select_related()` for FK, `prefetch_related()` for M2M/reverse:

```python
Post.objects.published().select_related('author').prefetch_related('tags')
```

### T7. Missing `X-Robots-Tag` control on utility endpoints

**Symptom:** search results pages, cart, and account endpoints indexable.

**Fix:** a small middleware or per-view header for `noindex` on utility paths;
keep them crawlable (no robots.txt block) so the header is seen.

## Launch Checklist

- [ ] Every template overrides `{% block title %}`; zero duplicates on sampling.
- [ ] Canonicals absolute, escaped, tracking parameters stripped.
- [ ] `SECURE_PROXY_SSL_HEADER` set before `SECURE_SSL_REDIRECT`; single-hop HTTPS.
- [ ] Sitemap querysets filtered to published rows; `lastmod` from real edit dates.
- [ ] View counters use `F()`/`update()`, not `.save()`.
- [ ] List views pass a query-count budget (no N+1).
- [ ] Utility endpoints carry `noindex` headers, not robots.txt blocks.
