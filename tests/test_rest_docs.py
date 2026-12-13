from pathlib import Path

from docscout.analyze.elsewhere import docs_elsewhere, doc_links, published_docs, sibling_repos
from docscout.analyze.apitypes.base import DocsContext
from docscout.analyze.apitypes.rest import RestApi
from docscout.analyze.tree import OwnedFile
from docscout.analyze.apitypes.rest_prose import analyze_docs, analyze_text
from docscout.find.github import NotFound

FIXTURES = Path(__file__).parent / "fixtures"


def readme(name):
    return (FIXTURES / "readmes" / name).read_text()


def blob(path, size=1000):
    return {"path": path, "type": "blob", "size": size}


class FakeGitHub:
    def __init__(self, files=None, owner_repos=()):
        self.files = files or {}
        self.owner_repos = list(owner_repos)
        self.fetched = []

    def get_file(self, full_name, path, ref=None, max_bytes=None):
        self.fetched.append(path)
        if path not in self.files:
            raise NotFound(404, "Not Found")
        return self.files[path]

    def list_owner_repos(self, owner):
        return self.owner_repos


def ctx(gh, tree=(), text="", repo=None, confidence=0.6):
    return DocsContext(gh=gh, full_name="org/app", repo=repo or {}, tree=list(tree), readme=text, head_sha="abc123", type_confidence=confidence)


# ---------------------------------------------------------------------- prose


def test_thin_readme_endpoints_are_missing_almost_everything():
    endpoints = analyze_text(readme("thin.md"))
    assert [e.label for e in endpoints] == ["GET /api/bookmarks", "POST /api/bookmarks", "DELETE /api/bookmarks/{id}"]
    assert all(e.completeness <= 0.25 for e in endpoints)
    assert all("request example" in e.missing and "response example" in e.missing for e in endpoints)


def test_thorough_readme_endpoints_are_complete():
    endpoints = analyze_text(readme("thorough.md"))
    assert [e.label for e in endpoints] == ["GET /api/checks", "POST /api/checks"]
    for e in endpoints:
        assert e.missing == [], (e.label, e.missing)
        assert e.completeness == 1.0


def test_table_rows_get_descriptions_from_their_cells_but_no_examples():
    endpoints = {e.label: e for e in analyze_text(readme("table.md"))}
    assert "description" not in endpoints["GET /api/notes"].missing
    assert "description" in endpoints["POST /api/notes"].missing
    assert all("request example" in e.missing for e in endpoints.values())


def test_findings_count_missing_pieces_across_files():
    result = analyze_docs([("README", readme("thin.md")), ("docs/api.md", readme("thorough.md"))])
    assert len(result.endpoints) == 5 and result.source == "README"
    texts = [f.text for f in result.findings()]
    assert "3/5 endpoints have no request example" in texts


# ---------------------------------------------------------------------- elsewhere


def test_docs_elsewhere_signals():
    text = (
        "See the [documentation](https://docs.myapp.example/api) and ![build](https://img.shields.io/x.svg) "
        "[code](https://github.com/org/app) and [framework docs](https://framework.org/docs)"
    )
    assert doc_links(text, "org/myapp") == ["docs.myapp.example/api"]  # the page, not just the site
    owner = [{"full_name": "org/app"}, {"full_name": "org/app-docs"}, {"full_name": "org/website"}, {"full_name": "org/cli"}]
    assert sibling_repos(owner, "org/app") == ["org/app-docs", "org/website"]
    reasons = docs_elsewhere({"homepage": "https://app.example.com"}, text, owner, "org/myapp")
    assert reasons[0] == "Project website: app.example.com"
    assert "Separate docs repo: org/website" in reasons and "Separate docs repo: org/app-docs" not in reasons  # another project's


def test_docs_signals_must_belong_to_this_project():
    # Seen in the first daily report (13 Oct): another Apache project's site, and Django's own docs.
    apache = [{"full_name": f"apache/project{i}"} for i in range(40)] + [{"full_name": "apache/tvm-site"}, {"full_name": "apache/airflow-site"}]
    assert sibling_repos(apache, "apache/ofbiz-framework") == []
    assert sibling_repos(apache + [{"full_name": "apache/ofbiz-site"}], "apache/ofbiz-framework") == ["apache/ofbiz-site"]
    assert doc_links("Built with [Django](https://docs.djangoproject.com/en/5.0/).", "DjangoCRM/django-crm") == []
    assert doc_links("Read [the docs](https://django-crm-admin.readthedocs.io).", "DjangoCRM/django-crm") == ["django-crm-admin.readthedocs.io"]
    # A generic docs repo counts when the owner is the product, however many repos it has.
    kuzzle = [{"full_name": f"kuzzleio/sdk-{i}"} for i in range(40)] + [{"full_name": "kuzzleio/documentation"}]
    assert sibling_repos(kuzzle, "kuzzleio/kuzzle") == ["kuzzleio/documentation"]
    assert sibling_repos([{"full_name": "MylarComics/mylar3-website"}], "MylarComics/mylar3") == ["MylarComics/mylar3-website"]


def test_internal_design_notes_are_not_api_docs():
    gh = FakeGitHub({"docs/adr-001/step-15-audit/A3-api.md": readme("thin.md").encode()})
    gap = RestApi().analyze(ctx(gh, [blob("docs/adr-001/step-15-audit/A3-api.md")], "# App", confidence=0.9))
    assert gh.fetched == [] and gap is None


def test_ai_agent_instructions_are_not_api_docs():
    # Seen 15 Oct: ChurchCRM's instructions for coding agents were read as its API docs.
    path = ".agents/skills/app/api-development.md"
    gh = FakeGitHub({path: readme("thin.md").encode()})
    gap = RestApi().analyze(ctx(gh, [blob(path)], "# App", confidence=0.9))
    assert gh.fetched == [] and gap is None


def test_docs_published_as_pages():
    tree = [blob("mkdocs.yml"), blob("conf.py")]
    assert published_docs({}, "", tree, [], "org/app") == ["Docs site built from this repo (mkdocs.yml)"]
    assert published_docs({}, "", [blob("docs/source/conf.py")], [], "org/app") == ["Docs site built from this repo (docs/source/conf.py)"]
    assert published_docs({}, "", [blob("conf.py"), blob("_config.yml")], [], "org/app") == []  # could be anything
    assert published_docs({"homepage": "https://docs.app.dev"}, "", [], [], "org/app") == ["Docs website: docs.app.dev"]
    assert published_docs({"homepage": "https://app.dev"}, "", [], [], "org/app") == []  # a plain homepage isn't docs
    assert published_docs({}, "", [], [{"full_name": "org/app-docs"}], "org/app") == ["Separate docs repo: org/app-docs"]
    # Seen 16 Oct: badges and someone else's article about the project aren't its docs.
    text = (
        "[![Go Reference](https://pkg.go.dev/badge/org/app.svg)](https://pkg.go.dev/org/app)\n"
        "[A guide to it](https://smarthomescene.com/guides/app-setup/)\n"
        "[Documentation](https://app.dev/docs)\n"
    )
    assert published_docs({}, text, [], [], "org/app") == ["Docs website: app.dev/docs"]


# ---------------------------------------------------------------------- RestApi.analyze


def test_specs_named_otherwise_are_found():
    # Seen 15 Oct: dagu's api/v1/api.yaml and ChurchCRM's docs/openapi/generated/public-api.yaml were missed.
    spec = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    tree = [blob("web/src/api.json"), blob("api/v1/api.yaml"), blob("docs/openapi/package.json")]
    gh = FakeGitHub({"web/src/api.json": b'{"baseUrl": "/api"}', "api/v1/api.yaml": spec})
    gap = RestApi().analyze(ctx(gh, tree))
    assert gap.kind == "spec" and gap.location == "api/v1/api.yaml"
    assert gh.fetched == ["api/v1/api.yaml", "web/src/api.json"]  # not a spec: skipped; package.json: never fetched

    gh = FakeGitHub({"docs/openapi/generated/public-api.yaml": spec})
    gap = RestApi().analyze(ctx(gh, [blob("docs/openapi/generated/public-api.yaml")]))
    assert gap.location == "docs/openapi/generated/public-api.yaml" and gap.generated


def test_published_docs_come_with_any_gap():
    spec = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    gap = RestApi().analyze(ctx(FakeGitHub({"openapi.yaml": spec}), [blob("openapi.yaml"), blob("mkdocs.yml")]))
    assert gap.kind == "spec" and gap.published == ["Docs site built from this repo (mkdocs.yml)"]
    gap = RestApi().analyze(ctx(FakeGitHub(), [], readme("thin.md")))
    assert gap.kind == "prose" and gap.published == ["API docs in Markdown on GitHub (the README)"]


def test_owned_spec_wins_and_is_fetched_at_the_commit():
    spec = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    gh = FakeGitHub({"api/openapi.yaml": spec})
    gap = RestApi().analyze(ctx(gh, [blob("api/openapi.yaml"), blob("vendor/x/openapi.yaml")], readme("thorough.md")))
    assert gap.kind == "spec" and gap.score == 65.5 and gap.location == "api/openapi.yaml"  # the 6 Nov measuring rules
    assert gap.summary == "OpenAPI 3.0.3, 4 operations, hand-written" and gap.effort_units == 4
    assert gh.fetched == ["api/openapi.yaml"]  # the vendored spec is never fetched


def test_generated_spec_suggests_editing_annotations():
    spec = b"# Code generated by swag. DO NOT EDIT\n" + (FIXTURES / "specs" / "bare.yaml").read_bytes()
    gap = RestApi().analyze(ctx(FakeGitHub({"docs/swagger.yaml": spec}), [blob("docs/swagger.yaml")]))
    assert gap.generated and "code annotations" in gap.suggestion


def test_spec_with_a_generator_file_beside_it_is_generated():
    # Seen 16 Oct: autentico's docs/swagger.json has no marker; swag puts it in docs/docs.go.
    spec = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    tree = [blob("docs/swagger.yaml"), blob("docs/docs.go")]
    gap = RestApi().analyze(ctx(FakeGitHub({"docs/swagger.yaml": spec}), tree))
    assert gap.generated and gap.summary.endswith("generated") and "code annotations" in gap.suggestion
    gap = RestApi().analyze(ctx(FakeGitHub({"docs/swagger.yaml": spec}), [blob("docs/swagger.yaml"), blob("cmd/docs.go")]))
    assert not gap.generated  # a docs.go elsewhere says nothing about this spec


def test_a_generated_clients_spec_is_measured_only_when_the_repo_has_no_other():
    # Seen 9 Nov at boxlite: the analytics client's input spec and a Go client's copy were measured
    # instead of boxlite's own openapi/box.openapi.yaml; openapitools.json took one of the 4 fetches.
    bare, good = ((FIXTURES / "specs" / n).read_bytes() for n in ("bare.yaml", "good.yaml"))
    tree = [
        blob("apps/openapitools.json"),
        blob("openapi/box.openapi.yaml"),
        blob("apps/libs/analytics-api-client/swagger.json"), blob("apps/libs/analytics-api-client/src/.openapi-generator/FILES"),
        blob("apps/libs/api-client-go/api/openapi.yaml"), blob("apps/libs/api-client-go/.openapi-generator/FILES"),
    ]
    files = {"openapi/box.openapi.yaml": good, "apps/libs/analytics-api-client/swagger.json": bare, "apps/libs/api-client-go/api/openapi.yaml": bare}
    gh = FakeGitHub(files)
    gap = RestApi().analyze(ctx(gh, tree))
    assert gap.location == "openapi/box.openapi.yaml" and gh.fetched == ["openapi/box.openapi.yaml"]  # the worse client specs aren't even fetched
    only = [e for e in tree if e["path"] != "openapi/box.openapi.yaml"]
    assert RestApi().analyze(ctx(FakeGitHub(files), only)).location in files  # with no other spec, as before


def test_a_repo_the_generator_wrote_whole_and_an_sdk_folder_beside_the_spec_change_nothing():
    bare = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    gh = FakeGitHub({"api/openapi.yaml": bare, "openapi.yaml": bare})
    whole = [blob("api/openapi.yaml"), blob(".openapi-generator/FILES")]  # .openapi-generator/ at the root
    assert RestApi().analyze(ctx(gh, whole)).location == "api/openapi.yaml"
    root_spec = [blob("openapi.yaml"), blob("api/openapi.yaml"), blob("sdk/.openapi-generator/FILES")]  # an SDK generated from the root spec
    assert RestApi().spec_files(root_spec) == ([OwnedFile("openapi.yaml", 1000), OwnedFile("api/openapi.yaml", 1000)], [])


def test_thin_prose_without_spec():
    gap = RestApi().analyze(ctx(FakeGitHub(), [], readme("thin.md")))
    assert gap.kind == "prose" and gap.score >= 75 and gap.effort_units == 3
    assert gap.location is None and gap.check_manually == []


def test_complete_prose_suggests_an_openapi_spec():
    gap = RestApi().analyze(ctx(FakeGitHub(), [], readme("thorough.md")))
    assert gap.kind == "prose" and gap.score == 35 and "OpenAPI spec" in gap.suggestion


def test_api_docs_file_in_the_repo_is_read():
    gh = FakeGitHub({"docs/API.md": readme("thorough.md").encode()})
    gap = RestApi().analyze(ctx(gh, [blob("docs/API.md"), blob("tests/api.md")], "# App"))
    assert gap.kind == "prose" and gap.location == "docs/API.md"
    assert "tests/api.md" not in gh.fetched


def test_signs_of_docs_elsewhere_cap_the_gap():
    text = readme("thin.md") + "\nOpen Swagger UI at /docs once it's running.\n"
    gap = RestApi().analyze(ctx(FakeGitHub(), [], text, repo={"homepage": "https://bookmarks.example.com"}))
    assert gap.kind == "prose" and gap.score == 50
    assert any("Swagger UI" in r for r in gap.check_manually)
    assert "Project website: bookmarks.example.com" in gap.check_manually


def test_no_endpoints_but_docs_elsewhere():
    gap = RestApi().analyze(ctx(FakeGitHub(owner_repos=[{"full_name": "org/docs"}]), [], "# App\nA tracker."))
    assert gap.kind == "elsewhere" and gap.score == 40 and gap.check_manually == ["Separate docs repo: org/docs"]


def test_finding_nothing_is_not_reported():
    # Dropped 16 Oct: it rests only on not finding docs (VoucherVault's were in its GitHub wiki).
    assert RestApi().analyze(ctx(FakeGitHub(), [], "# App", confidence=0.6)) is None
    assert RestApi().analyze(ctx(FakeGitHub(), [], "# App", confidence=0.95)) is None


def test_framework_docs_links_and_docs_hosts_are_not_mistaken_for_project_docs():
    text = (
        "Install via [Laravel docs](https://laravel.com/docs/installation). "
        "Full guide at [our docs](https://docs.2fauth.app/getting-started) and https://docs.2fauth.app."
    )
    assert doc_links(text, "Bubka/2FAuth") == ["docs.2fauth.app/getting-started"]
    # Neither link is this project's docs ("org/app") nor a sign of Swagger UI: nothing to report.
    assert RestApi().analyze(ctx(FakeGitHub(), [], text, confidence=0.9)) is None
    fastapi = RestApi().analyze(ctx(FakeGitHub(), [], "Open http://localhost:8000/docs for the API.", confidence=0.9))
    assert any("Swagger UI" in r for r in fastapi.check_manually)


def test_implementing_a_specification_does_not_make_a_project_a_tool(now):
    from conftest import iso

    from docscout.find.classify import classify

    meta = {"full_name": "project-zot/zot", "created_at": iso(900), "topics": [],
            "description": "A production-ready vendor-neutral OCI image registry, based on the OCI Distribution Specification"}  # fmt: skip
    c = classify(meta, now=now, api_types=[RestApi()])
    assert c.project_type != "api_tooling" and not any("tool words" in r for r in c.reasons)


# ---------------------------------------------------------------------- M8 step 8b: whose spec, and generated?


def test_specs_that_arent_the_projects_own_api_are_skipped():
    # From the contribution skill's trial (16-19 Nov): a temporary file (dittofeed), a feature's design
    # contract (OpenELIS, spec-kit) and another project's specs copied in (vibemon's spec/e2b/).
    bare = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    temporary, contract = ".tmp/open-api-apps.json", "specs/OGC-284-barcode/contracts/barcode.openapi.yml"
    vendored, own = "spec/e2b/infra/spec/openapi.yml", "api/openapi.yaml"
    tree = [blob(temporary), blob(contract), blob(vendored), blob("spec/e2b/SOURCES.md"), blob(own)]
    gh = FakeGitHub({temporary: bare, contract: bare, vendored: bare, own: bare})
    assert RestApi().spec_files(tree) == ([OwnedFile(own, 1000)], [])
    assert RestApi().analyze(ctx(gh, tree)).location == own and gh.fetched == [own]
    api = RestApi()
    assert api.excluded_reason(temporary, tree) == "it's in a hidden folder"
    assert api.excluded_reason(contract, tree) == "it's a feature's design contract"
    assert api.excluded_reason(vendored, tree) == "it's another project's spec, copied into the repo"
    assert api.excluded_reason(own, tree) is None
    assert api.excluded_reason("spec/openapi.yml", [blob("SOURCES.md"), blob("spec/openapi.yml")]) is None  # a note at the root says nothing


def test_a_spec_a_script_writes_is_generated():
    bare = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    # In or below the spec's folder, by name alone: neuronpedia, openreader and gaia (19 Nov).
    for script in ("apps/graph/dump_openapi.py", "apps/graph/scripts/generate-openapi.ts", "apps/graph/agent/export_openapi.py"):
        gh = FakeGitHub({"apps/graph/openapi.json": bare})
        gap = RestApi().analyze(ctx(gh, [blob("apps/graph/openapi.json"), blob(script)]))
        assert gap.generated and "code annotations" in gap.suggestion and gh.fetched == ["apps/graph/openapi.json"], script
    # Elsewhere, only when its text names the spec: bull-board writes website/docs/public/openapi.json
    # from packages/api/scripts/generateOpenApi.ts, through scripts/openapi/artifacts.ts.
    spec = "website/docs/public/openapi.json"
    tree = [blob(spec), blob("packages/api/scripts/generateOpenApi.ts"), blob("packages/api/scripts/openapi/artifacts.ts")]
    files = {spec: bare, "packages/api/scripts/generateOpenApi.ts": b"import { writeArtifacts } from './openapi/artifacts';",
             "packages/api/scripts/openapi/artifacts.ts": b"export const SPEC_PATH = path.join(REPO_ROOT, 'website/docs/public/openapi.json');"}
    assert RestApi().analyze(ctx(FakeGitHub(files), tree)).generated
    files["packages/api/scripts/openapi/artifacts.ts"] = b"export const SPEC_PATH = 'openapi.json';"  # a default name could be any spec
    assert not RestApi().analyze(ctx(FakeGitHub(files), tree)).generated
    # A script that generates a client from the spec has another name, and isn't a sign.
    gh = FakeGitHub({"api/openapi.yaml": bare})
    assert not RestApi().analyze(ctx(gh, [blob("api/openapi.yaml"), blob("api/generate-openapi-client.sh")])).generated


def test_a_spec_with_a_frameworks_default_title_is_generated():
    from docscout.analyze.apitypes.openapi import score_spec

    bare = (FIXTURES / "specs" / "bare.yaml").read_bytes()
    assert not score_spec(bare, "openapi.yaml").generated
    assert score_spec(bare.replace(b"title: Uptime", b"title: FastAPI"), "openapi.yaml").generated  # neuronpedia's apps/graph/openapi.json


def test_design_contracts_and_contributor_guides_arent_read_as_api_docs():
    # OpenELIS's design contracts also come as Markdown, and dittofeed's guide for contributors
    # explains how to update the API reference (M8, 19 Nov).
    page = (FIXTURES / "readmes" / "thin.md").read_bytes()
    contract, guide, real = "specs/479-reporting-mvp/contracts/export-api.md", "packages/docs/contributing/updating-api-docs.mdx", "docs/api.md"
    gh = FakeGitHub({contract: page, guide: page, real: page})
    gap = RestApi().analyze(ctx(gh, [blob(contract), blob(guide), blob(real)]))
    assert gap.kind == "prose" and gap.location == real and gh.fetched == [real]


def test_a_folder_named_vendor_isnt_a_note_that_files_were_copied_in():
    # hydrodactyl, 19 Nov: its public/vendor/ and resources/views/vendor/ folders made its own
    # public/docs/openapi.yaml count as another project's spec on the first live run.
    tree = [{"path": "public/vendor", "type": "tree"}, {"path": "app/Services/Marketplace/Sources", "type": "tree"},
            blob("public/vendor/app.js"), blob("public/docs/openapi.yaml")]  # fmt: skip
    assert RestApi().excluded_reason("public/docs/openapi.yaml", tree) is None
    assert RestApi().spec_files(tree) == ([OwnedFile("public/docs/openapi.yaml", 1000)], [])
    assert RestApi().excluded_reason("spec/e2b/openapi.yml", [blob("spec/e2b/SOURCES.md"), blob("spec/e2b/openapi.yml")])  # a note file still counts
