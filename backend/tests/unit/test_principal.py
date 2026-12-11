"""`Principal` is shared by every module, so it lives in `app.common`."""

from dataclasses import FrozenInstanceError
from uuid import uuid4

import pytest


def principal():
    from app.common.principal import Principal

    return Principal(
        id=uuid4(),
        family_id=uuid4(),
        name="An",
        email="an@example.com",
        is_superuser=False,
    )


def test_principal_is_immutable():
    user = principal()
    with pytest.raises(FrozenInstanceError):
        user.is_superuser = True  # type: ignore[misc]


def test_the_old_import_path_is_the_same_class():
    from app.common.dependencies.auth import Principal as from_dependencies
    from app.common.principal import Principal

    assert from_dependencies is Principal


def test_principal_needs_every_field():
    from app.common.principal import Principal

    with pytest.raises(TypeError):
        Principal(id=uuid4(), family_id=uuid4())  # type: ignore[call-arg]
