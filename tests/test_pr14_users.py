import re
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from io import BytesIO, StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db.models.deletion import ProtectedError
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from payments.models import Invoice, Payer, Payment
from users.management.commands.setup_payment_roles import MANAGER_GROUP

PASSWORD = "Strong-test-passphrase-47!"
NEW_PASSWORD = "Another-test-passphrase-92!"


@pytest.fixture(autouse=True)
def fast_password_hashes():
    with override_settings(
        PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
    ):
        yield


@pytest.fixture
def account(orm_database):
    return get_user_model().objects.create_user(
        username="alice", name="Алиса", email="alice@example.com", password=PASSWORD
    )


@pytest.fixture
def other_account(orm_database):
    return get_user_model().objects.create_user(
        username="bob", name="Борис", email="bob@example.com", password=PASSWORD
    )


@pytest.fixture
def owner_client(client, account):
    client.force_login(account)
    return client


@pytest.fixture
def records(account, other_account):
    payer = Payer.objects.create(full_name="Общий плательщик")
    invoice = Invoice.objects.create(
        payer=payer, account_number="PRIVATE-1", amount_cents=10000
    )
    return [
        Payment.objects.create(
            invoice=invoice, user=user, amount_cents=amount, method=Payment.Method.CARD
        )
        for user, amount in ((account, 5000), (other_account, 9000), (None, 3000))
    ]


def registration_data(**changes):
    return {
        "username": "new-user",
        "name": "  Новый   пользователь  ",
        "email": "NEW@example.com",
        "password1": PASSWORD,
        "password2": PASSWORD,
        **changes,
    }


def payment_data(payment, **changes):
    return {
        "payer": payment.invoice.payer_id,
        "invoice": payment.invoice_id,
        "amount_cents": payment.amount_cents,
        "method": payment.method,
        "paid_at": timezone.localtime(timezone.now() - timedelta(days=1)).isoformat(),
        **changes,
    }


def test_custom_user_model_keeps_table_and_standard_capabilities(account):
    assert isinstance(account, AbstractUser)
    assert account._meta.label == "users.User"
    assert account._meta.db_table == "auth_user"
    assert account.check_password(PASSWORD)
    assert str(account) == "Алиса"


def test_custom_user_admin_exposes_profile_and_read_only_payment_history(
    manager_client, account, records
):
    response = manager_client.get(
        reverse("admin:users_user_changelist"), {"q": "alice"}
    )
    assert response.status_code == 200
    assert response.context["cl"].result_count == 1
    assert manager_client.get(reverse("admin:users_user_add")).status_code == 200
    response = manager_client.get(reverse("admin:users_user_change", args=[account.pk]))
    assert response.status_code == 200
    assert "name" in response.context["adminform"].form.fields
    inline = response.context["inline_admin_formsets"][0]
    assert not inline.has_add_permission
    assert not inline.has_change_permission
    assert not inline.has_delete_permission
    assert list(inline.formset.queryset) == [records[0]]


def test_registration_confirmation_and_privilege_fields_are_not_writable(client):
    response = client.post(
        reverse("users:register"), registration_data(is_staff="on", is_superuser="on")
    )
    assert response.status_code == 302
    assert response.url == reverse("users:register_done")
    user = get_user_model().objects.get(username="new-user")
    assert user.name == "Новый пользователь"
    assert user.email == "new@example.com"
    assert user.password != PASSWORD and user.check_password(PASSWORD)
    assert not user.is_staff and not user.is_superuser
    assert not user.groups.exists() and not user.user_permissions.exists()
    assert "_auth_user_id" not in client.session
    assert "Регистрация завершена" in client.get(response.url).content.decode()


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"username": "alice"}, "username"),
        ({"username": "ALICE"}, "username"),
        ({"username": "invalid name!"}, "username"),
        ({"email": "ALICE@example.com"}, "email"),
        ({"email": "bad-address"}, "email"),
        ({"email": ""}, "email"),
        ({"name": "   "}, "name"),
        ({"password2": "does-not-match"}, "password2"),
        ({"password1": "123", "password2": "123"}, "password2"),
    ],
)
def test_registration_validation_does_not_create_account(
    client, account, changes, field
):
    response = client.post(reverse("users:register"), registration_data(**changes))
    assert response.status_code == 200
    assert field in response.context["form"].errors
    assert get_user_model().objects.count() == 1


def test_login_logout_next_and_navigation(client, account):
    assert client.get(reverse("users:login")).context["site_name"] == "Учёт платежей"
    response = client.get(reverse("users:profile"))
    assert response.status_code == 302
    assert (
        "next=%2Fusers%2Fprofile%2F" in response.url
        or "next=/users/profile/" in response.url
    )
    response = client.post(
        reverse("users:login"),
        {
            "username": account.username,
            "password": PASSWORD,
            "next": reverse("users:profile"),
        },
    )
    assert response.status_code == 302 and response.url == reverse("users:profile")
    html = client.get("/").content.decode()
    assert "Алиса" in html and "Выйти" in html
    assert client.get(reverse("users:logout")).status_code == 405
    assert client.post(reverse("users:logout")).status_code == 302
    assert "_auth_user_id" not in client.session
    html = client.get("/").content.decode()
    assert "Войти" in html and "Регистрация" in html
    assert "Выйти" not in html


@pytest.mark.parametrize(
    "next_url", ["https://example.net/phishing", "//example.net/phishing"]
)
def test_login_rejects_external_redirect(client, account, next_url):
    response = client.post(
        reverse("users:login"),
        {"username": account.username, "password": PASSWORD, "next": next_url},
    )
    assert response.url == reverse("payments:list")


def test_wrong_password_and_inactive_accounts_cannot_login(client, account):
    url = reverse("users:login")
    response = client.post(url, {"username": account.username, "password": "wrong"})
    assert response.context["form"].errors
    assert "_auth_user_id" not in client.session
    account.is_active = False
    account.save(update_fields=["is_active"])
    response = client.post(url, {"username": account.username, "password": PASSWORD})
    assert response.context["form"].errors
    assert "_auth_user_id" not in client.session


def test_profile_can_only_update_current_users_name_and_email(
    owner_client, account, other_account
):
    url = reverse("users:profile_edit")
    response = owner_client.get(url)
    assert set(response.context["form"].fields) == {"name", "email"}
    response = owner_client.post(
        url,
        {
            "name": "Алиса обновлённая",
            "email": "updated@example.com",
            "username": "hacked",
            "pk": other_account.pk,
            "is_staff": "on",
        },
    )
    assert response.status_code == 302
    account.refresh_from_db()
    other_account.refresh_from_db()
    assert account.username == "alice" and not account.is_staff
    assert (
        account.name == "Алиса обновлённая" and account.email == "updated@example.com"
    )
    assert other_account.name == "Борис"
    response = owner_client.post(url, {"name": "  ", "email": other_account.email})
    assert {"name", "email"} <= set(response.context["form"].errors)
    account.refresh_from_db()
    assert account.email == "updated@example.com"


def test_password_change_checks_old_password_and_preserves_session(
    owner_client, account
):
    url = reverse("users:password_change")
    response = owner_client.post(
        url,
        {
            "old_password": "wrong",
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )
    assert "old_password" in response.context["form"].errors
    response = owner_client.post(
        url,
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )
    assert response.status_code == 302
    assert response.url == reverse("users:password_change_done")
    account.refresh_from_db()
    assert account.check_password(NEW_PASSWORD) and not account.check_password(PASSWORD)
    assert owner_client.get(reverse("users:profile")).status_code == 200


def test_full_password_reset_and_single_use_token(client, account):
    mail.outbox.clear()
    response = client.post(reverse("users:password_reset"), {"email": account.email})
    assert response.status_code == 302
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [account.email]
    link = re.search(r"http://testserver(/users/reset/\S+)", mail.outbox[0].body).group(
        1
    )
    response = client.get(link)
    assert response.status_code == 302
    confirm_url = response.url
    assert client.get(confirm_url).context["validlink"]
    response = client.post(
        confirm_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
    )
    assert response.status_code == 302
    assert response.url == reverse("users:password_reset_complete")
    assert client.get(response.url).status_code == 200
    account.refresh_from_db()
    assert account.check_password(NEW_PASSWORD)
    assert not client.get(link).context["validlink"]


@pytest.mark.parametrize("kind", ["unknown", "inactive", "unusable"])
def test_reset_does_not_disclose_unavailable_account(client, account, kind):
    mail.outbox.clear()
    email = account.email
    if kind == "unknown":
        email = "missing@example.com"
    elif kind == "inactive":
        account.is_active = False
        account.save(update_fields=["is_active"])
    else:
        account.set_unusable_password()
        account.save(update_fields=["password"])
    response = client.post(reverse("users:password_reset"), {"email": email})
    assert response.url == reverse("users:password_reset_done")
    assert not mail.outbox


def test_password_reset_writes_real_email_to_file(client, account, tmp_path):
    with override_settings(
        MAILERS={
            "default": {
                "BACKEND": "django.core.mail.backends.filebased.EmailBackend",
                "OPTIONS": {"file_path": tmp_path},
            }
        }
    ):
        response = client.post(
            reverse("users:password_reset"), {"email": account.email}
        )
    assert response.status_code == 302
    files = list(tmp_path.iterdir())
    assert len(files) == 1
    message = BytesParser(policy=policy.default).parsebytes(files[0].read_bytes())
    assert account.email in message["To"]
    assert "http://testserver/users/reset/" in message.get_content()


@pytest.mark.parametrize(
    "route", ["list", "search", "partial", "create", "payer_create", "invoice_create"]
)
def test_anonymous_payment_pages_require_login(client, route):
    response = client.get(reverse(f"payments:{route}"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login") + "?next=")


def test_ownership_filtering_direct_urls_and_public_invoice_do_not_leak(
    client, owner_client, records
):
    own, foreign, orphan = records
    response = owner_client.get(reverse("payments:list"))
    assert list(response.context["payments"]) == [own]
    assert owner_client.get(own.get_absolute_url()).status_code == 200
    for payment in (foreign, orphan):
        assert owner_client.get(payment.get_absolute_url()).status_code == 404
        edit = reverse("payments:update", args=[payment.pk])
        assert owner_client.get(edit).status_code == 404
        assert (
            owner_client.post(edit, payment_data(payment, amount_cents=1)).status_code
            == 404
        )
        assert (
            owner_client.post(reverse("payments:cancel", args=[payment.pk])).status_code
            == 404
        )
        payment.refresh_from_db()
        assert not payment.is_cancelled
    response = owner_client.get(own.invoice.get_absolute_url())
    assert list(response.context["payments"]) == [own]
    anonymous = Client()
    response = anonymous.get(own.invoice.get_absolute_url())
    assert response.status_code == 200
    assert not list(response.context["payments"])
    for url in (
        "/",
        reverse("payments:invoices"),
        reverse("payments:payers"),
        reverse("payments:summary"),
    ):
        assert anonymous.get(url).status_code == 200


def test_payment_owner_is_assigned_by_server_and_cannot_be_changed(
    owner_client, account, other_account, records
):
    own = records[0]
    response = owner_client.post(
        reverse("payments:create"),
        payment_data(own, user=other_account.pk, user_id=other_account.pk),
    )
    assert response.status_code == 302
    created = Payment.objects.get(pk=response.url.strip("/").split("/")[-1])
    assert created.user_id == account.pk
    response = owner_client.post(
        reverse("payments:update", args=[created.pk]),
        payment_data(created, user=other_account.pk, amount_cents=12000),
    )
    assert response.status_code == 302
    created.refresh_from_db()
    assert created.user_id == account.pk and created.status == Payment.Status.OVERPAID
    assert (
        owner_client.post(reverse("payments:cancel", args=[created.pk])).status_code
        == 302
    )
    created.refresh_from_db()
    assert created.is_cancelled
    with pytest.raises(ProtectedError):
        account.delete()


def test_roles_are_idempotent_and_revoke_on_next_request(
    owner_client, account, records
):
    output = StringIO()
    call_command("setup_payment_roles", stdout=output)
    call_command("setup_payment_roles", stdout=output)
    group = Group.objects.get(name=MANAGER_GROUP)
    assert group.permissions.count() == 3
    foreign = records[1]
    account.groups.add(group)
    response = owner_client.get(reverse("payments:list"))
    assert set(response.context["payments"]) == set(records)
    assert response.context["is_manager"]
    assert "Менеджер" in response.content.decode()
    assert (
        owner_client.get(reverse("payments:update", args=[foreign.pk])).status_code
        == 200
    )
    account.groups.remove(group)
    assert owner_client.get(foreign.get_absolute_url()).status_code == 404
    assert not owner_client.get("/").context["is_manager"]


def test_view_change_and_cancel_permissions_are_independent(
    owner_client, account, records
):
    foreign = records[1]
    account.user_permissions.add(Permission.objects.get(codename="view_payment"))
    response = owner_client.get(foreign.get_absolute_url())
    assert response.status_code == 200
    assert (
        not response.context["can_edit_payment"]
        and not response.context["can_cancel_payment"]
    )
    edit_url = reverse("payments:update", args=[foreign.pk])
    cancel_url = reverse("payments:cancel", args=[foreign.pk])
    assert owner_client.get(edit_url).status_code == 404
    assert owner_client.post(cancel_url).status_code == 404
    account.user_permissions.add(Permission.objects.get(codename="change_payment"))
    assert (
        owner_client.post(
            edit_url, payment_data(foreign, amount_cents=11000)
        ).status_code
        == 302
    )
    assert owner_client.post(cancel_url).status_code == 404
    account.user_permissions.add(Permission.objects.get(codename="cancel_payment"))
    assert owner_client.post(cancel_url).status_code == 302


@pytest.mark.parametrize("action", ["change", "cancel"])
def test_action_permission_without_view_returns_to_accessible_page(
    owner_client, account, records, action
):
    account.user_permissions.add(Permission.objects.get(codename=f"{action}_payment"))
    foreign = records[1]
    assert owner_client.get(foreign.get_absolute_url()).status_code == 404
    route = "update" if action == "change" else "cancel"
    response = owner_client.post(
        reverse(f"payments:{route}", args=[foreign.pk]), payment_data(foreign)
    )
    assert response.status_code == 302
    assert response.url == reverse("payments:list")
    assert owner_client.get(response.url).status_code == 200


def test_receipt_is_protected_even_by_direct_file_url(owner_client, records, tmp_path):
    own, foreign, _ = records
    stream = BytesIO()
    Image.new("RGB", (4, 4), "white").save(stream, format="PNG")
    with override_settings(MEDIA_ROOT=tmp_path):
        for payment in (own, foreign):
            payment.receipt.save(
                f"{payment.pk}.png",
                SimpleUploadedFile("receipt.png", stream.getvalue()),
            )
        response = owner_client.get(own.receipt.url)
        assert response.status_code == 200
        assert response["Cache-Control"] == "private, no-store"
        assert b"".join(response.streaming_content).startswith(b"\x89PNG")
        assert owner_client.get(foreign.receipt.url).status_code == 404
        assert Client().get(own.receipt.url).status_code == 302
        assert owner_client.get("/media/../config/settings.py").status_code == 404


@pytest.mark.parametrize(
    "route",
    [
        "register",
        "login",
        "logout",
        "profile_edit",
        "password_change",
        "password_reset",
    ],
)
def test_user_mutations_require_csrf(account, route):
    client = Client(enforce_csrf_checks=True)
    client.force_login(account)
    response = client.post(reverse(f"users:{route}"), {})
    assert response.status_code == 403
