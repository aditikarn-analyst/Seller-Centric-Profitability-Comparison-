"""Comprehensive tests for Phase 2 & Phase 3 backend hardening, catalog APIs,
research history persistence, security, and boundary fixes.
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.db.seed.seeder import seed_all
from app.db.session import get_db
from app.main import create_app
from app.models import Base, Comparison, FeeComponent, FeeRule, Platform, Product, User
from app.services.component_engine import ComponentComparisonEngine, _margin
from app.services.fee_engine import ComparisonEngine, ProductInput


@pytest.fixture()
def api_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _rec):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    session = TestingSession()
    seed_all(session)

    def override_get_db():
        yield session

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, session

    session.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


def _register_and_login(client: TestClient, email="seller@example.com", password="password123", name="Seller"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "name": name},
    )
    assert reg.status_code == 201, reg.text
    tok = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


class TestConfigSecurity:
    def test_production_rejects_default_jwt_secret(self):
        with pytest.raises(ValidationError):
            Settings(
                environment="production",
                jwt_secret_key="change-me-in-production",
                _env_file=None,
            )

    def test_production_rejects_short_jwt_secret(self):
        with pytest.raises(ValidationError):
            Settings(
                environment="production",
                jwt_secret_key="short-secret",
                _env_file=None,
            )

    def test_production_accepts_strong_jwt_secret(self):
        s = Settings(
            environment="production",
            jwt_secret_key="a" * 40,
            cors_origins="https://app.vercel.app/ , https://other.example.com/",
            _env_file=None,
        )
        assert s.cors_origins_list == [
            "https://app.vercel.app",
            "https://other.example.com",
        ]


class TestAuthHardening:
    def test_email_normalized_case_insensitively(self, api_client):
        client, _ = api_client
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "  Seller@Example.COM ", "password": "password123", "name": "  Jane  "},
        )
        assert reg.status_code == 201
        assert reg.json()["email"] == "seller@example.com"
        assert reg.json()["name"] == "Jane"

        dup = client.post(
            "/api/v1/auth/register",
            json={"email": "seller@example.com", "password": "password123", "name": "Other"},
        )
        assert dup.status_code == 409

        login = client.post(
            "/api/v1/auth/login",
            json={"email": "SELLER@EXAMPLE.COM", "password": "password123"},
        )
        assert login.status_code == 200

    def test_invalid_email_rejected_422(self, api_client):
        client, _ = api_client
        r = client.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email", "password": "password123", "name": "Bad"},
        )
        assert r.status_code == 422

    def test_overlong_bcrypt_password_never_500s(self, api_client):
        client, _ = api_client
        # > 72 bytes rejected cleanly on register with 422
        r_reg = client.post(
            "/api/v1/auth/register",
            json={"email": "long@example.com", "password": "a" * 80, "name": "Long"},
        )
        assert r_reg.status_code == 422

        # Multi-byte UTF-8 under 72 chars but > 72 bytes rejected with 422
        r_utf8 = client.post(
            "/api/v1/auth/register",
            json={"email": "utf8@example.com", "password": "é" * 40, "name": "Utf8"},
        )
        assert r_utf8.status_code == 422

        # On login, >72 bytes returns 401 cleanly (not 500)
        _register_and_login(client, email="ok@example.com")
        r_login = client.post(
            "/api/v1/auth/login",
            json={"email": "ok@example.com", "password": "a" * 90},
        )
        assert r_login.status_code == 401
        assert verify_password("a" * 90, hash_password("password123")) is False


class TestAdminFeeRuleProtection:
    RULE_PAYLOAD = {
        "platform_id": 1,
        "category": "Home & Kitchen",
        "price_band_min": "0.00",
        "price_band_max": "500.00",
        "commission_pct": "10.00",
        "fixed_fee": "20.00",
        "shipping_slab_weight_g": 500,
        "shipping_fee": "40.00",
        "payment_gateway_pct": "2.00",
        "gst_pct": "18.00",
        "effective_from": "2026-08-01",
        "source_url": "https://example.com/fees",
        "date_accessed": "2026-08-09",
    }

    def test_regular_seller_cannot_insert_fee_rule(self, api_client):
        client, _ = api_client
        headers = _register_and_login(client, email="regular@example.com")
        r = client.post("/api/v1/fee-rules", json=self.RULE_PAYLOAD, headers=headers)
        assert r.status_code == 403

    def test_admin_can_insert_fee_rule(self, api_client):
        client, session = api_client
        headers = _register_and_login(client, email="admin@example.com")
        user = session.scalar(select(User).where(User.email == "admin@example.com"))
        user.is_admin = True
        session.commit()

        r = client.post("/api/v1/fee-rules", json=self.RULE_PAYLOAD, headers=headers)
        assert r.status_code == 201
        assert r.json()["commission_pct"] == "10.00"

        # Invalid price band rejected with 422
        bad = {**self.RULE_PAYLOAD, "price_band_min": "500.00", "price_band_max": "100.00"}
        assert client.post("/api/v1/fee-rules", json=bad, headers=headers).status_code == 422


class TestAmazonPriceBoundaryAndRounding:
    def test_amazon_1000_exact_is_zero_commission_while_flipkart_is_unverifiable(self, db_session):
        seed_all(db_session)
        engine = ComponentComparisonEngine(db_session)

        at_1000 = engine.compare(
            ProductInput("Home & Kitchen", Decimal("450.00"), Decimal("1000.00"), 400),
            on_date=date(2026, 8, 9),
        )
        az_1000 = next(r for r in at_1000.results if r.platform_name == "Amazon")
        fk_1000 = next(r for r in at_1000.results if r.platform_name == "Flipkart")

        az_comm = next(c for c in az_1000.components if c.component_type == "COMMISSION")
        fk_comm = next(c for c in fk_1000.components if c.component_type == "COMMISSION")
        assert az_comm.amount_min == Decimal("0.00")
        assert az_comm.verification_status == "VERIFIED"
        assert fk_comm.value_kind == "NOT_VERIFIABLE"

        above_1000 = engine.compare(
            ProductInput("Home & Kitchen", Decimal("450.00"), Decimal("1000.01"), 400),
            on_date=date(2026, 8, 9),
        )
        az_above = next(r for r in above_1000.results if r.platform_name == "Amazon")
        az_comm_above = next(c for c in az_above.components if c.component_type == "COMMISSION")
        assert az_comm_above.value_kind == "RANGE"
        assert az_comm_above.amount_min > Decimal("0.00")

    def test_component_margin_uses_round_half_up(self):
        # 0.005 * 100 / 200 -> 0.0025% ... pick exact halfway case:
        # profit=1, selling=800 -> 0.125% -> ROUND_HALF_UP = 0.13 (banker's would be 0.12!)
        assert _margin(Decimal("1.00"), Decimal("800.00")) == Decimal("0.13")

    def test_missing_component_excluded_reason_names_missing(self, db_session):
        seed_all(db_session)
        meesho = db_session.scalar(select(Platform).where(Platform.name == "Meesho"))
        db_session.query(FeeComponent).filter(
            FeeComponent.platform_id == meesho.platform_id,
            FeeComponent.category == "Home & Kitchen",
            FeeComponent.component_type == "SHIPPING",
        ).delete()
        db_session.commit()

        outcome = ComponentComparisonEngine(db_session).compare(
            ProductInput("Home & Kitchen", Decimal("450.00"), Decimal("999.00"), 400),
            on_date=date(2026, 8, 9),
        )
        meesho_excl = next(e for e in outcome.excluded if e["platform"] == "Meesho")
        assert any("SHIPPING missing" in reason for reason in meesho_excl["reasons"])


class TestResearchHistoryAndCatalogAPIs:
    BODY = {
        "name": "Steel Water Bottle",
        "category": "Home & Kitchen",
        "cost_price": "450.00",
        "selling_price": "999.00",
        "weight_g": 400,
    }

    def test_authenticated_research_compare_persists_and_paginates_history(self, api_client):
        client, _ = api_client
        headers = _register_and_login(client, email="hist@example.com")

        r1 = client.post("/api/v1/compare/research", json=self.BODY, headers=headers)
        assert r1.status_code == 200
        assert r1.json()["research_comparison_id"] >= 1

        r2 = client.post(
            "/api/v1/compare/research",
            json={**self.BODY, "name": "Coffee Mug", "selling_price": "599.00"},
            headers=headers,
        )
        assert r2.status_code == 200

        hist = client.get("/api/v1/comparisons/research?limit=1&offset=0", headers=headers)
        assert hist.status_code == 200
        body = hist.json()
        assert body["total"] == 2
        assert len(body["items"]) == 1
        assert body["items"][0]["product_name"] == "Coffee Mug"
        assert body["items"][0]["definitive_winner"] == "Meesho"
        assert len(body["items"][0]["results"]) >= 3

        page2 = client.get("/api/v1/comparisons/research?limit=1&offset=1", headers=headers).json()
        assert page2["items"][0]["product_name"] == "Steel Water Bottle"

    def test_anonymous_research_compare_does_not_persist(self, api_client):
        client, _ = api_client
        r = client.post("/api/v1/compare/research", json=self.BODY)
        assert r.status_code == 200
        assert "research_comparison_id" not in r.json()

    def test_legacy_history_includes_product_and_platform_names(self, api_client):
        client, _ = api_client
        headers = _register_and_login(client, email="legacy@example.com")
        client.post("/api/v1/compare", json=self.BODY, headers=headers)
        rows = client.get("/api/v1/comparisons?limit=5&offset=0", headers=headers).json()
        assert len(rows) >= 2
        assert rows[0]["product_name"] == "Steel Water Bottle"
        assert rows[0]["platform_name"] is not None

    def test_catalog_endpoints(self, api_client):
        client, _ = api_client
        cats = client.get("/api/v1/product-categories")
        assert cats.status_code == 200
        cat_names = [c["name"] for c in cats.json()["categories"]]
        assert len(cat_names) == 9
        assert "Home & Kitchen" in cat_names

        plats = client.get("/api/v1/platforms?verified_only=true")
        assert plats.status_code == 200
        names = {p["name"] for p in plats.json()["platforms"]}
        assert names == {"Amazon", "Flipkart", "Meesho"}

        all_seller = client.get("/api/v1/platforms")
        assert all_seller.status_code == 200
        assert all(p["seller_supported"] is True for p in all_seller.json()["platforms"])


class TestBulkHardeningAndReadiness:
    def test_bulk_rejects_nan_and_negative_rows_without_500(self, api_client):
        client, _ = api_client
        headers = _register_and_login(client, email="bulk@example.com")
        csv_data = (
            "category,cost_price,selling_price,weight_g\n"
            "Home & Kitchen,450.00,999.00,400\n"
            "Home & Kitchen,,999.00,400\n"
            "Home & Kitchen,-10.00,999.00,400\n"
            "Home & Kitchen,450.00,0,400\n"
            "Home & Kitchen,450.00,999.00,-5\n"
        )
        r = client.post(
            "/api/v1/compare/bulk",
            files={"file": ("test.csv", csv_data, "text/csv")},
            headers=headers,
        )
        assert r.status_code == 200
        body = r.json()
        assert body["total_rows"] == 5
        assert body["processed"] == 1
        assert body["failed"] == 4

    def test_bulk_rejects_oversized_upload_413(self, api_client):
        client, _ = api_client
        headers = _register_and_login(client, email="big@example.com")
        huge = b"a" * (2 * 1024 * 1024 + 10)
        r = client.post(
            "/api/v1/compare/bulk",
            files={"file": ("huge.csv", huge, "text/csv")},
            headers=headers,
        )
        assert r.status_code == 413

    def test_readiness_endpoint_returns_ready(self, api_client):
        client, _ = api_client
        r = client.get("/health/ready")
        assert r.status_code == 200
        assert r.json()["database"] == "ok"

    def test_large_negative_margin_persists_without_overflow(self, api_client):
        client, _ = api_client
        headers = _register_and_login(client, email="loss@example.com")
        r = client.post(
            "/api/v1/compare",
            json={
                "name": "Heavy Loss Item",
                "category": "Home & Kitchen",
                "cost_price": "5000.00",
                "selling_price": "100.00",
                "weight_g": 400,
            },
            headers=headers,
        )
        assert r.status_code == 200
        hist = client.get("/api/v1/comparisons", headers=headers).json()
        assert any(Decimal(row["margin_pct"]) < Decimal("-1000.00") for row in hist)

    def test_seeder_migrates_legacy_amazon_1000_band_idempotently(self, db_session):
        seed_all(db_session)
        amazon = db_session.scalar(select(Platform).where(Platform.name == "Amazon"))
        # Simulate an older DB seeded with 1000.00 boundary
        under = db_session.scalar(
            select(FeeComponent).where(
                FeeComponent.platform_id == amazon.platform_id,
                FeeComponent.category == "Home & Kitchen",
                FeeComponent.component_type == "COMMISSION",
                FeeComponent.price_band_min == Decimal("0.00"),
            )
        )
        under.price_band_max = Decimal("1000.00")
        db_session.commit()

        before_count = db_session.query(FeeComponent).count()
        seed_all(db_session)
        after_count = db_session.query(FeeComponent).count()
        assert after_count == before_count
        db_session.refresh(under)
        assert under.price_band_max == Decimal("1000.01")

    def test_alembic_upgrade_and_downgrade_roundtrip(self, tmp_path, monkeypatch):
        """Verify all Alembic migrations apply cleanly and the latest revision downgrades/upgrades."""
        from pathlib import Path
        from alembic import command
        from alembic.config import Config
        from app.core import config as app_config

        db_file = tmp_path / "alembic_test.db"
        db_url = f"sqlite:///{db_file}"
        monkeypatch.setattr(app_config.settings, "database_url", db_url)

        backend_dir = Path(__file__).resolve().parents[1]
        cfg = Config(str(backend_dir / "alembic.ini"))
        cfg.set_main_option("script_location", str(backend_dir / "alembic"))

        command.upgrade(cfg, "head")
        command.downgrade(cfg, "-1")
        command.upgrade(cfg, "head")

