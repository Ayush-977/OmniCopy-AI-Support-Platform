from app.services.vector_service import _owner_filter


def test_vector_filter_is_scoped_to_current_user():
    assert _owner_filter(42) == {"user_id": {"$eq": 42}}


def test_vector_filter_excludes_current_ticket_without_dropping_owner_scope():
    assert _owner_filter(42, 99) == {
        "$and": [
            {"user_id": {"$eq": 42}},
            {"ticket_id": {"$ne": 99}},
        ]
    }
